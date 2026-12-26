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
        env["PROGRAMDATA"]=root
        params=StdioServerParameters(command=str(exe),args=["--stdio"],env=env)
        async with stdio_client(params) as streams:
            async with ClientSession(*streams) as session:
                await session.initialize()
                names={t.name for t in (await session.list_tools()).tools}
                called=set()
                async def call(name,**args):
                    res=await session.call_tool(name,args)
                    assert not res.isError,str(res.content)
                    called.add(name)
                    print("OK",name)
                    if not res.content:
                        assert name=="tools",name
                        return []
                    text=res.content[0].text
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
                await call("diagnostics")
                await call("list_projects")
                basejob=await call("base_cabinet")
                await call("pantry_cabinet")
                await call("face_frame",width=24,height=30)
                side=basejob["case"]["project"]
                first=await call("sheet_parts",project=side,sheet=1)
                idx=next(p["index"] for p in first["parts"] if p["name"] in ("Left","Right"))
                await call("add_dogbones",project=side,sheet=1,index=idx)
                upper=await call("upper_cabinet")
                u=upper["case"]["project"]
                val=await call("validate_geometry",project=u,sheet=1)
                assert val["operations"]["SHELF_PIN_5MM"]==76
                await call("optimize_nesting",project=u)
                await call("generate_cutlist",project=u)
                await call("estimate_material",project=u,price_per_sheet=45)
                panel=await call("panel_layout",parts=[dict(name="Side",width=12,height=32)])
                ref=dict(project=panel["project"],sheet=1,index=1)
                await call("add_shelf_pins",**ref)
                await call("add_dados",offsets=[1,28],**ref)
                await call("add_rabbets",edge="right",**ref)
                await call("hinge_cups",edge="left",heights_mm=[80,700],**ref)
                snapshot=Path(root)/"CarveLink"/"job-v3.txt"
                snapshot.write_text("48 96 0.75\nV3 1 1 0 111\n")
                await call("validate_job",project=u,sheet=1)
                snapshot.write_text("48 96 0.75\nV3 1 0 1 222\n")
                for name,args in [("stage_profile",dict(side="outside",depth_inches=.125)),
                                  ("stage_pocket",dict(depth_inches=.25)),("stage_drilling",{})]:
                    await call(name,**args)
                    await call("cancel_pending")
                assert names==called,names-called
                print("Verified",len(names),"MCP tools")
if __name__=="__main__": asyncio.run(verify())
