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
if __name__=="__main__":unittest.main()
