import unittest
from agent import patch, render, DEFAULT
import os

class LabTests(unittest.TestCase):
    def test_patch(self):
        edit='<<<<<<< SEARCH\nfoo\n=======\nbar\n>>>>>>> REPLACE'
        self.assertEqual(patch('foo',edit),'bar')
        for text in ('', 'foofoo'):
            with self.assertRaises(ValueError):
                patch(text, edit)
        with self.assertRaises(ValueError):
            patch('foo', edit+'\n<<<<<<< SEARCH')

    @unittest.skipUnless(os.getenv('VT_DOCKER_TEST'), 'requires local lab image')
    def test_container(self):
        source="""from PIL import Image
import os, socket
assert os.getuid()==65534
assert 'CREATOR_LLM_API_KEY' not in os.environ
assert len(socket.if_nameindex())==1
assert not os.path.exists('/workspace')
def frame(t):
    return Image.new('RGB',(960,540),(int(t*20),50,10))
"""
        self.assertTrue(render(source).startswith(b'\xff\xd8'))
        self.assertEqual(render(source,export=True)[4:8],b'ftyp')
        with self.assertRaisesRegex(ValueError,'RuntimeError'):
            render('raise RuntimeError("demo")')


class StreamTests(unittest.TestCase):
    def test_stream(self):
        from unittest.mock import patch as mock_patch
        from agent import stream_glm
        cfg = dict(CREATOR_LLM_BASE_URL='https://example.invalid', CREATOR_LLM_API_KEY='test')
        with mock_patch('agent.requests.post') as req:
            response = req.return_value.__enter__.return_value
            response.iter_lines.return_value = [
                b'data: {"choices":[{"delta":{"reasoning_content":"private"}}]}',
                b'data: {"choices":[{"delta":{"content":"WRITE"}}]}',
                b'data: {"choices":[{"delta":{},"finish_reason":"stop"}]}',
                b'data: {"choices":[],"usage":{"total_tokens":123}}',
                b'data: [DONE]']
            result = stream_glm(cfg, dict(model='test'))
            self.assertNotIn('private', str(result))
            self.assertEqual(result['usage']['total_tokens'],123)
            self.assertEqual(result['choices'][0]['message']['content'],'WRITE')
            response.iter_lines.return_value = [b'data: {"choices":[{"delta":{"content":"unfinished"}}]}']
            with self.assertRaises(RuntimeError):
                stream_glm(cfg, dict(model='test'))
