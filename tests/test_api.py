import unittest, os
from unittest.mock import patch
from backend.app import handler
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
if __name__=="__main__":unittest.main()
