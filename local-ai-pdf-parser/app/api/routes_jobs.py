from fastapi import APIRouter, HTTPException
from app.database import get_db
from app.models import JobStatusResponse

router = APIRouter()


@router.get("/{job_id}", response_model=JobStatusResponse)
async def get_job(job_id: str):
    conn = get_db()
    job = conn.execute("SELECT * FROM jobs WHERE job_id = ?", (job_id,)).fetchone()
    conn.close()
    if not job:
        raise HTTPException(404, "Job not found")
    return JobStatusResponse(
        job_id=job["job_id"],
        doc_id=job["doc_id"],
        status=job["status"],
        progress={
            "total_pages": job["total_pages"] or 0,
            "parsed_pages": job["parsed_pages"] or 0,
            "vision_pages": 0,
            "failed_pages": job["failed_pages"] or 0,
        },
    )
