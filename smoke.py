import asyncio
from pathlib import Path
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

async def check():
    config=StdioServerParameters(command=str(Path("dist/CarveLink.exe").resolve()),args=["--stdio"])
    async with stdio_client(config) as streams:
        async with ClientSession(*streams) as session:
            await session.initialize()
            print([t.name for t in (await session.list_tools()).tools])
            for name,args in [("queue_status",{}),("cabinet",dict(width=25,height=34.5,depth=20.75,shelves=2))]:
                response=await session.call_tool(name,args)
                print(response.content[0].text)
                assert not response.isError
            import json
            key=json.loads(response.content[0].text)["project"]
            preview=await session.call_tool("preview_profile",dict(project=key,sheet=1))
            print(preview.content[0].text)
            assert not preview.isError

asyncio.run(check())

