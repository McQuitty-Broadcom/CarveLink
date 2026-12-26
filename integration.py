"""Use a disposable data directory for queue tests and the real server for the demo."""
import asyncio,json,os,sys,tempfile
from pathlib import Path
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

async def verify():
    exe=Path(sys.argv[1]).resolve() if len(sys.argv)>1 else Path("dist/CarveLink.exe").resolve()
    with tempfile.TemporaryDirectory() as root:
        env=dict(os.environ)
        env["LOCALAPPDATA"]=root
        env["USERPROFILE"]=root
        params=StdioServerParameters(command=str(exe),args=["--stdio"],env=env)
        async with stdio_client(params) as streams:
            async with ClientSession(*streams) as session:
                await session.initialize()
                names={t.name for t in (await session.list_tools()).tools}
                called=set()
                async def call(name,**args):
                    res=await session.call_tool(name,args)
                    assert not res.isError,res.content[0].text
                    called.add(name)
                    text=res.content[0].text
                    print("OK",name)
                    try: return json.loads(text)
                    except ValueError: return text
                assert await call("queue_status")=="Idle"
                await call("inspect_job")
                await call("tools")
                await call("cabinet",width=25,height=34.5,depth=20.75)
                await call("door_cabinet",width=30,height=36,depth=20)
                result=await call("drawer_cabinet",width=25,height=34.5,depth=20.75,front_heights=[7,11,16])
                assert result["boxes"]["sheets"]==1
                base=Path(result["case"]["directory"])
                assert Path(root) in base.parents
                await call("panel_layout",parts=[dict(name="Panel",width=12,height=20,quantity=3)])
                g=await call("draw",width=48,height=96,thickness=.75,polygons=[[[1,1],[4,1],[4,4],[1,4]]])
                key=g["project"]
                await call("move_part",project=key,sheet=1,index=1,dx=2,dy=3)
                await call("preview_profile",project=key,sheet=1)
                assert (await call("sheet_parts",project=key,sheet=1))["parts"][0]["width"]==3
                inbox=base.parent/"Inbox"
                inbox.mkdir(exist_ok=True)
                for ext in ["dxf","svg"]:
                    name="drawing."+ext
                    (inbox/name).write_bytes((base/("1."+ext)).read_bytes())
                    await call("import_drawing",filename=name,width=48,height=96,thickness=.75)
                await call("stage_sheet",project=key,sheet=1)
                assert key in await call("queue_status")
                await call("cancel_pending")
                await call("stage_profile",side="outside",depth_inches=.125)
                await call("cancel_pending")
                assert names==called,names-called
                print("Verified",len(names),"MCP tools")
if __name__=="__main__": asyncio.run(verify())
