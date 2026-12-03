import unittest, os
from unittest.mock import patch
from backend.app import handler, dates, report_data, ApiError
def ev(path,auth="",q=None,method="GET"):
 return {"rawPath":path,"headers":{"authorization":auth},"requestContext":{"http":{"method":method}},"queryStringParameters":q}
class Tests(unittest.TestCase):
 @patch.dict(os.environ,{"YOUTUBE_API_KEY":"a"*64},clear=True)
 def test_unauthorized(self): self.assertEqual(handler(ev("/api/youtube/channel"),None)["statusCode"],401)
 @patch.dict(os.environ,{"YOUTUBE_API_KEY":"a"*64},clear=True)
 def test_missing_creds(self): self.assertEqual(handler(ev("/api/youtube/channel","Bearer "+"a"*64),None)["statusCode"],503)
 def test_health(self): self.assertEqual(handler(ev("/health"),None)["statusCode"],200)
 def test_method(self): self.assertEqual(handler(ev("/health",method="POST"),None)["statusCode"],405)
 @patch.dict(os.environ,{"YOUTUBE_API_KEY":"a"*64},clear=True)
 def test_date_validation(self): self.assertEqual(handler(ev("/api/youtube/daily","Bearer "+"a"*64,{"startDate":"invalid"}),None)["statusCode"],400)
 @patch.dict(os.environ,{"YOUTUBE_API_KEY":"a"*64},clear=True)
 def test_revenue_disabled(self): self.assertEqual(handler(ev("/api/youtube/revenue","Bearer "+"a"*64),None)["statusCode"],403)
 def test_preflight_production(self):
  event=ev("/api/youtube/channel",method="OPTIONS")
  event["headers"]={"origin":"https://yt-status.warmycat.com","access-control-request-method":"GET","access-control-request-headers":"authorization"}
  response=handler(event,None)
  self.assertEqual(response["statusCode"],204)
  self.assertEqual(response["headers"]["Access-Control-Allow-Origin"],"https://yt-status.warmycat.com")
  self.assertEqual(response["body"],"")
 def test_preflight_old_origin(self):
  event=ev("/api/youtube/channel",method="OPTIONS")
  event["headers"]={"origin":"https://mti0224.github.io","access-control-request-method":"GET","access-control-request-headers":"authorization"}
  self.assertEqual(handler(event,None)["statusCode"],403)
 def test_monthly_range(self):
  self.assertEqual(dates({"startDate":"2016-01-01","endDate":"2026-01-01","granularity":"month"},"daily"),("2016-01-01","2026-01-01"))
 def test_monthly_requires_first_days(self):
  with self.assertRaises(ApiError) as ctx: dates({"startDate":"2024-02-02","endDate":"2024-03-01","granularity":"month"},"daily")
  self.assertEqual(ctx.exception.code,"INVALID_MONTH_RANGE")
 def test_long_daily_rejected(self):
  with self.assertRaises(ApiError): dates({"startDate":"2024-01-01","endDate":"2025-02-01"},"daily")
 def test_lifetime_overview_range(self):
  self.assertEqual(dates({"startDate":"2006-01-01","endDate":"2026-01-01"},"overview"),("2006-01-01","2026-01-01"))
 @patch("backend.app.access_token",return_value="test-token")
 @patch("backend.app.analytics",return_value=[{"month":"2024-02","views":10}])
 def test_monthly_dimension(self,analytics_mock,token_mock):
  result=report_data("daily",{"startDate":"2024-02-01","endDate":"2024-03-01","granularity":"month"})
  self.assertEqual(result["rows"][0]["month"],"2024-02")
  self.assertEqual(analytics_mock.call_args.args[-2:],("month","month"))
if __name__=="__main__":unittest.main()
