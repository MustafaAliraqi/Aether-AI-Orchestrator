"""Validated JSON benchmark-feed ingestion. No fabricated leaderboard scraping."""
import asyncio
from datetime import UTC, datetime

import httpx

from aether.catalog import ModelCatalog
from aether.schemas import ModelProfile

REQUIRED_EVIDENCE={"source","benchmark","observed_at","task"}


def validate_evidence(profile:ModelProfile)->None:
 if not profile.evidence: raise ValueError(f"{profile.id}: evidence required")
 for item in profile.evidence:
  missing=REQUIRED_EVIDENCE-set(item)
  if missing: raise ValueError(f"{profile.id}: evidence missing {', '.join(sorted(missing))}")


async def refresh_feeds(urls:list[str],catalog:ModelCatalog)->dict:
 async def fetch(url):
  async with httpx.AsyncClient(timeout=25,follow_redirects=True) as client:
   response=await client.get(url,headers={"Accept":"application/json"}); response.raise_for_status(); payload=response.json()
  records=payload.get("models",payload) if isinstance(payload,dict) else payload
  if not isinstance(records,list): raise ValueError("feed must be an array or contain models array")  # noqa: TRY004 - malformed input, not a type bug
  profiles=[ModelProfile.model_validate(row) for row in records]
  for profile in profiles: validate_evidence(profile)
  for profile in profiles: catalog.upsert(profile)
  return {"url":url,"imported":len(profiles),"status":"ok"}
 results=await asyncio.gather(*(fetch(url) for url in urls),return_exceptions=True)
 return {"feeds":[{"status":"error","error":str(x)} if isinstance(x,Exception) else x for x in results],
         "refreshed_at":datetime.now(UTC).isoformat()}
