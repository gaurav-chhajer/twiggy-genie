import asyncio
import json
import httpx
from model_stream import completion

def test_fragmented_stream_tool_calls_and_usage():
    chunks=[
        {"choices":[{"delta":{"content":"Checking "}}]},
        {"choices":[{"delta":{"tool_calls":[{"index":0,"id":"call_1","function":{"name":"search_restaurants","arguments":"{\"query\":"}}]}}]},
        {"choices":[{"delta":{"tool_calls":[{"index":0,"function":{"arguments":"\"dosa\"}"}}]}}]},
        {"choices":[],"usage":{"prompt_tokens":100,"completion_tokens":10}},
    ]
    content="".join("data: "+json.dumps(chunk)+"\n\n" for chunk in chunks)+"data: [DONE]\n\n"
    async def run():
        events=[]
        async def emit(event):events.append(event)
        transport=httpx.MockTransport(lambda request:httpx.Response(200,text=content))
        async with httpx.AsyncClient(transport=transport) as client:
            result=await completion(client,"https://example.test",{},{"model":"test"},emit)
        call=result["choices"][0]["message"]["tool_calls"][0]
        assert call["id"]=="call_1"
        assert json.loads(call["function"]["arguments"])=={"query":"dosa"}
        assert result["usage"]["prompt_tokens"]==100
        assert events==[{"type":"text_delta","text":"Checking "},{"type":"text_reset"}]
    asyncio.run(run())

