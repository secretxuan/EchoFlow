"""
日报 API 路由
"""
import json
from datetime import datetime
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse

from app.core.deps import DBSession, CurrentUserId
from app.domain.schemas import (
    ReportResponse, ReportListResponse, ReportUpdate,
    ReportGenerateRequest, BaseResponse
)
from app.services import ReportService
from app.agents import DailyReportGenerator
from app.infrastructure.repositories import EventRepository, ReportRepository
from app.infrastructure.llm import LLMProviderFactory
from app.worker.tasks import generate_daily_report

router = APIRouter(prefix="/reports")


def get_report_service(db: DBSession) -> ReportService:
    """获取日报服务实例"""
    return ReportService(report_repo=ReportRepository(db))


def get_report_generator(db: DBSession) -> DailyReportGenerator:
    """获取日报生成器实例"""
    return DailyReportGenerator(
        event_repo=EventRepository(db),
        report_repo=ReportRepository(db),
        llm_factory=LLMProviderFactory()
    )


@router.get("", response_model=ReportListResponse)
async def list_reports(
    user_id: CurrentUserId,
    report_service: ReportService = Depends(get_report_service),
    limit: int = Query(30, ge=1, le=100),
    offset: int = Query(0, ge=0)
):
    """获取日报列表"""
    result = await report_service.list_reports(
        user_id=UUID(user_id),
        limit=limit,
        offset=offset
    )
    
    return ReportListResponse(
        total=result["total"],
        items=[ReportResponse.model_validate(r) for r in result["items"]]
    )


@router.get("/today")
async def get_today_report(
    user_id: CurrentUserId,
    report_service: ReportService = Depends(get_report_service)
):
    """获取今日日报"""
    report = await report_service.get_report_by_date(
        user_id=UUID(user_id),
        date=datetime.utcnow()
    )
    
    if not report:
        return {"exists": False, "report": None}
    
    return {
        "exists": True,
        "report": ReportResponse.model_validate(report)
    }


@router.get("/by-date")
async def get_report_by_date(
    user_id: CurrentUserId,
    report_service: ReportService = Depends(get_report_service),
    date: datetime = Query(...)
):
    """根据日期获取日报"""
    report = await report_service.get_report_by_date(
        user_id=UUID(user_id),
        date=date
    )
    
    if not report:
        return {"exists": False, "report": None}
    
    return {
        "exists": True,
        "report": ReportResponse.model_validate(report)
    }


@router.get("/shared/{share_token}", response_model=ReportResponse)
async def get_shared_report(
    share_token: str,
    report_service: ReportService = Depends(get_report_service)
):
    """获取分享的日报（无需登录）"""
    report = await report_service.get_shared_report(share_token)
    return ReportResponse.model_validate(report)


@router.get("/{report_id}", response_model=ReportResponse)
async def get_report(
    report_id: UUID,
    user_id: CurrentUserId,
    report_service: ReportService = Depends(get_report_service)
):
    """获取日报详情"""
    report = await report_service.get_report(report_id, UUID(user_id))
    return ReportResponse.model_validate(report)


@router.put("/{report_id}", response_model=ReportResponse)
async def update_report(
    report_id: UUID,
    data: ReportUpdate,
    user_id: CurrentUserId,
    report_service: ReportService = Depends(get_report_service)
):
    """更新日报"""
    report = await report_service.update_report(
        report_id=report_id,
        user_id=UUID(user_id),
        update_data=data
    )
    return ReportResponse.model_validate(report)


@router.post("/generate", response_model=ReportResponse)
async def generate_report(
    data: ReportGenerateRequest,
    user_id: CurrentUserId,
    generator: DailyReportGenerator = Depends(get_report_generator)
):
    """
    立即生成日报
    可选择同步生成（等待）或异步生成（后台）
    """
    date = data.date or datetime.utcnow()
    
    # 同步生成
    report = await generator.generate_report(
        user_id=UUID(user_id),
        report_date=date,
        regenerate=data.regenerate
    )
    
    return ReportResponse.model_validate(report)


@router.post("/generate/async")
async def generate_report_async(
    data: ReportGenerateRequest,
    user_id: CurrentUserId
):
    """异步生成日报（后台任务）"""
    date = data.date or datetime.utcnow()
    
    # 创建后台任务
    task = generate_daily_report.delay(
        user_id,
        date.isoformat() if date else None,
        data.regenerate
    )
    
    return {
        "message": "Report generation started",
        "task_id": task.id
    }


@router.post("/generate/stream")
async def generate_report_stream(
    data: ReportGenerateRequest,
    user_id: CurrentUserId,
    generator: DailyReportGenerator = Depends(get_report_generator)
):
    """
    流式生成日报（SSE 响应）
    
    SSE 消息格式:
    - data: {"type":"stage","stage":"loading","message":"...","progress":0.1}
    - data: {"type":"stage","stage":"analyzing","message":"...","progress":0.3}
    - data: {"type":"stage","stage":"summarizing","message":"...","progress":0.6}
    - data: {"type":"stage","stage":"finalizing","message":"...","progress":0.8}
    - data: {"type":"report","content":"完整日报内容..."}
    - data: {"type":"done","report_id":"...","report":{...}}
    - data: {"type":"error","message":"..."}
    """
    date = data.date or datetime.utcnow()
    
    async def generate():
        try:
            async for message in generator.generate_report_stream(
                user_id=UUID(user_id),
                report_date=date,
                regenerate=data.regenerate
            ):
                yield f"data: {json.dumps(message, ensure_ascii=False)}\n\n"
        except Exception as e:
            error_msg = {"type": "error", "message": f"生成日报时发生错误: {str(e)}"}
            yield f"data: {json.dumps(error_msg, ensure_ascii=False)}\n\n"
    
    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache, no-store, must-revalidate",
            "X-Accel-Buffering": "no",
            "Content-Type": "text/event-stream; charset=utf-8"
        }
    )


@router.post("/{report_id}/share")
async def share_report(
    report_id: UUID,
    user_id: CurrentUserId,
    report_service: ReportService = Depends(get_report_service)
):
    """分享日报，返回分享链接"""
    share_token = await report_service.share_report(report_id, UUID(user_id))
    return {
        "share_token": share_token,
        "share_url": f"/reports/shared/{share_token}"
    }


@router.post("/{report_id}/unshare", response_model=BaseResponse)
async def unshare_report(
    report_id: UUID,
    user_id: CurrentUserId,
    report_service: ReportService = Depends(get_report_service)
):
    """取消分享"""
    await report_service.unshare_report(report_id, UUID(user_id))
    return BaseResponse(message="Report unshared")


@router.delete("/{report_id}", response_model=BaseResponse)
async def delete_report(
    report_id: UUID,
    user_id: CurrentUserId,
    report_service: ReportService = Depends(get_report_service)
):
    """删除日报"""
    await report_service.delete_report(report_id, UUID(user_id))
    return BaseResponse(message="Report deleted")

