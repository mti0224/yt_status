import os, json, hmac, time, urllib.parse, urllib.request, urllib.error
from datetime import date, timedelta, datetime
from zoneinfo import ZoneInfo
from pathlib import Path

VERSION = "0.1.3"
BASE = "https://youtubeanalytics.googleapis.com/v2/reports"
DATA = "https://www.googleapis.com/youtube/v3/"
ORIGIN = "https://yt-status.warmycat.com"
METRICS = "views,estimatedMinutesWatched,averageViewDuration,subscribersGained,subscribersLost"
TOKEN = ("", 0)

class ApiError(Exception):
    def __init__(self, status, code, message):
        self.status, self.code, self.message = status, code, message

def reply(status, data, content_type="application/json; charset=utf-8"):
    return {"statusCode": status, "headers": {"Content-Type":content_type,
        "Cache-Control":"no-store", "X-Content-Type-Options":"nosniff",
        "Access-Control-Allow-Origin":ORIGIN, "Access-Control-Allow-Methods":"GET, OPTIONS",
        "Access-Control-Allow-Headers":"authorization, content-type, cache-control, pragma",
        "Access-Control-Max-Age":"300", "Vary":"Origin",
        "Referrer-Policy":"no-referrer", "X-Frame-Options":"DENY",
        "Content-Security-Policy":"default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self' https://yt-status-api.warmycat.com; img-src 'self' data:; base-uri 'none'; frame-ancestors 'none'"},
        "body":json.dumps(data,ensure_ascii=False) if content_type.startswith("application/json") else data}

def fetch(url, params=None, form=None, token=None):
    if params: url += "?" + urllib.parse.urlencode(params)
    headers = {"Accept":"application/json"}
    if token: headers["Authorization"] = "Bearer " + token
    if form: headers["Content-Type"] = "application/x-www-form-urlencoded"
    req = urllib.request.Request(url, data=urllib.parse.urlencode(form).encode() if form else None, headers=headers)
    try:
        with urllib.request.urlopen(req,timeout=8) as res: return json.load(res)
    except urllib.error.HTTPError as e:
        # Never expose upstream response bodies, which can contain sensitive fields.
        if form and e.code in (400,401): raise ApiError(503,"OAUTH_REAUTHORIZE","Google OAuth refresh failed; check or renew credentials.")
        if e.code == 403: raise ApiError(403,"GOOGLE_FORBIDDEN","Google refused this report; check scope, quota and permissions.")
        if e.code == 400: raise ApiError(422,"GOOGLE_REPORT_UNSUPPORTED","Google rejected the report parameters.")
        if e.code == 429: raise ApiError(429,"GOOGLE_RATE_LIMIT","Google rate limit reached.")
        raise ApiError(502,"GOOGLE_ERROR","Google API request failed.")
    except (OSError,ValueError):
        raise ApiError(502,"GOOGLE_UNAVAILABLE","Google API unavailable.")

def access_token():
    global TOKEN
    if TOKEN[0] and TOKEN[1] > time.time()+60: return TOKEN[0]
    names = ("GOOGLE_CLIENT_ID","GOOGLE_CLIENT_SECRET","GOOGLE_REFRESH_TOKEN")
    if not all(os.getenv(n) for n in names): raise ApiError(503,"NOT_CONFIGURED","Google credentials are not configured.")
    p = fetch("https://oauth2.googleapis.com/token",form={"client_id":os.environ[names[0]],"client_secret":os.environ[names[1]],"refresh_token":os.environ[names[2]],"grant_type":"refresh_token"})
    TOKEN = (p["access_token"],time.time()+int(p.get("expires_in",3600)))
    return TOKEN[0]

def dates(q, report):
    today = datetime.now(ZoneInfo("America/Los_Angeles")).date()
    try:
        end=date.fromisoformat(q.get("endDate") or str(today-timedelta(days=3)))
        start=date.fromisoformat(q.get("startDate") or str(end-timedelta(days=29)))
    except (ValueError,TypeError): raise ApiError(400,"INVALID_DATE","Use YYYY-MM-DD.")
    granularity=q.get("granularity","day")
    if report in ("daily","revenue") and granularity not in ("day","month"):
        raise ApiError(400,"INVALID_GRANULARITY","Use day or month.")
    if start>end or end>today or start<date(2005,1,1):
        raise ApiError(400,"INVALID_DATE_RANGE","Choose a valid date range from 2005 onward, ending no later than today.")
    if report in ("daily","revenue"):
        if granularity=="day" and (end-start).days>=366:
            raise ApiError(400,"INVALID_DATE_RANGE","Daily requests allow at most 366 days; split longer ranges.")
        if granularity=="month" and (start.day!=1 or end.day!=1):
            raise ApiError(400,"INVALID_MONTH_RANGE","Monthly requests require the first day of each boundary month.")
    return str(start),str(end)

def analytics(token,start,end,metrics,dimensions=None,sort=None,limit=None):
    p={"ids":"channel==MINE","startDate":start,"endDate":end,"metrics":metrics}
    if dimensions:p["dimensions"]=dimensions
    if sort:p["sort"]=sort
    if limit:p["maxResults"]=limit
    r=fetch(BASE,p,token=token)
    names=[c["name"] for c in r.get("columnHeaders",[])]
    return [dict(zip(names,row)) for row in r.get("rows",[])]

def report_data(report,q):
    if report=="channel":
        r=fetch(DATA+"channels",{"part":"snippet,statistics","mine":"true"},token=access_token())
        if not r.get("items"):raise ApiError(404,"CHANNEL_NOT_FOUND","No authorized channel.")
        c=r["items"][0]
        return {"id":c["id"],"title":c["snippet"]["title"],"publishedAt":c["snippet"].get("publishedAt"),"statistics":c.get("statistics",{})}
    start,end=dates(q,report)
    if report=="revenue" and os.getenv("ENABLE_REVENUE","false").lower()!="true":
        raise ApiError(403,"REVENUE_DISABLED","Revenue reporting is disabled.")
    try: limit=int(q.get("limit","20"))
    except (ValueError,TypeError):raise ApiError(400,"INVALID_LIMIT","limit must be an integer from 1 to 50.")
    if not 1<=limit<=50:raise ApiError(400,"INVALID_LIMIT","limit must be 1 to 50.")
    sort=q.get("sort","views")
    if report=="videos" and sort not in ("views","estimatedMinutesWatched","subscribersGained","subscribersLost"):
        raise ApiError(400,"INVALID_SORT","Unsupported sort metric.")
    t=access_token()
    if report=="overview": rows=analytics(t,start,end,METRICS)
    elif report=="daily":
        dimension=q.get("granularity","day")
        rows=analytics(t,start,end,METRICS,dimension,dimension)
    elif report=="videos":
        rows=analytics(t,start,end,"views,estimatedMinutesWatched,subscribersGained,subscribersLost","video","-"+sort,limit)
        if rows:
            details=fetch(DATA+"videos",{"part":"snippet","id":",".join(row["video"] for row in rows)},token=t)
            titles={v["id"]:v["snippet"]["title"] for v in details.get("items",[])}
            for row in rows:row["title"]=titles.get(row["video"])
    elif report=="audience":rows=analytics(t,start,end,"views,estimatedMinutesWatched","country","-views")
    elif report=="traffic":rows=analytics(t,start,end,"views,estimatedMinutesWatched","insightTrafficSourceType","-views")
    elif report=="revenue":
        dimension=q.get("granularity","day")
        rows=analytics(t,start,end,"estimatedRevenue,estimatedAdRevenue",dimension,dimension)
    return {"startDate":start,"endDate":end,"timeZone":"America/Los_Angeles","currency":"USD" if report=="revenue" else None,"rows":rows,"note":"Latest days and low-volume segments may be omitted by YouTube; missing is not zero."}

def handler(event,context):
    try:
        path=event.get("rawPath","/").rstrip("/") or "/"
        method=event.get("requestContext",{}).get("http",{}).get("method","GET")
        if method=="OPTIONS":
            headers={k.lower():v for k,v in (event.get("headers") or {}).items()}
            if headers.get("origin")!=ORIGIN or headers.get("access-control-request-method","").upper()!="GET":
                return reply(403,{"error":{"code":"CORS_FORBIDDEN"}})
            allowed={"authorization","content-type","cache-control","pragma"}
            requested={h.strip().lower() for h in headers.get("access-control-request-headers","").split(",") if h.strip()}
            if not requested.issubset(allowed):
                return reply(403,{"error":{"code":"CORS_HEADERS_FORBIDDEN"}})
            return reply(204,"","text/plain; charset=utf-8")
        if method!="GET":return reply(405,{"error":{"code":"METHOD_NOT_ALLOWED"}})
        if path=="/":return reply(200,Path(__file__).with_name("index.html").read_text(encoding="utf-8"),"text/html; charset=utf-8")
        if path=="/health":return reply(200,{"status":"ok","version":VERSION})
        reports=("channel","overview","daily","videos","audience","traffic","revenue")
        report=path.removeprefix("/api/youtube/")
        if path!="/api/youtube/"+report or report not in reports:return reply(404,{"error":{"code":"NOT_FOUND"}})
        headers={k.lower():v for k,v in (event.get("headers") or {}).items()}
        key=os.getenv("YOUTUBE_API_KEY","")
        if len(key)<32 or not hmac.compare_digest(headers.get("authorization","").encode(),("Bearer "+key).encode()):
            return reply(401,{"error":{"code":"UNAUTHORIZED","message":"Valid Bearer API key required."}})
        return reply(200,report_data(report,event.get("queryStringParameters") or {}))
    except ApiError as e:return reply(e.status,{"error":{"code":e.code,"message":e.message}})
    except Exception:return reply(500,{"error":{"code":"INTERNAL_ERROR","message":"Unexpected server error."}})
