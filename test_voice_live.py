import asyncio
from types import SimpleNamespace as NS
import unittest
from voice_live import VoiceError, exchange_voice, make_wav, read_voice_clip

class FakeSession:
    def __init__(self, with_tool=True):
        self.with_tool=with_tool
        self.responses=[]
    async def send_realtime_input(self, **kw):
        pass
    async def send_tool_response(self, **kw):
        self.responses.append(kw)
    async def receive(self):
        if self.with_tool:
            yield NS(tool_call=NS(function_calls=[NS(name="search_video_captions",args={"query":"animal"},id="q1")]))
        yield NS(server_content=NS(
            turn_complete=True,input_transcription=NS(text="What animal?"),
            output_transcription=NS(text="An elephant."),
            model_turn=NS(parts=[NS(inline_data=NS(data=b"\\x00\\x00",mime_type="audio/pcm;rate=24000"))]),
        ))

types=NS(ActivityStart=NS,ActivityEnd=NS,Blob=NS,FunctionResponse=NS)

class VoiceTests(unittest.TestCase):
    def test_valid_wav(self):
        pcm=bytes(6400)
        self.assertEqual(read_voice_clip(make_wav(pcm,16000)),pcm)
    def test_invalid_clip(self):
        with self.assertRaises(VoiceError):
            read_voice_clip(b"not a recording")
        with self.assertRaises(VoiceError):
            read_voice_clip(make_wav(bytes(6400),24000))
    def test_tool_before_audio(self):
        session=FakeSession()
        doc=NS(page_content="The video is about elephants.",metadata={"start_seconds":9})
        reply=asyncio.run(exchange_voice(session,types,b"unit-test",lambda query:[doc]))
        self.assertEqual(reply.documents,[doc])
        self.assertEqual(reply.answer,"An elephant.")
        self.assertTrue(reply.audio.startswith(b"RIFF"))
        self.assertEqual(session.responses[0]["function_responses"][0].response["sources"][0]["start_seconds"],9)
    def test_refuse_ungrounded_audio(self):
        with self.assertRaises(VoiceError):
            asyncio.run(exchange_voice(FakeSession(False),types,b"unit-test",lambda _:[]))
