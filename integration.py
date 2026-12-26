import bridge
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
                        assert name in ("tools","tracked_imports"),name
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
                sync=await call("sync_project",project=result["case"]["project"],filename="drawing.svg")
                rev=await call("sync_project",project=result["case"]["project"],filename="drawing.svg",review_id=sync["review_id"])
                assert rev["parent"]!=rev["project"]
                snapshot=Path(root)/"CarveLink"/bridge.SNAPSHOT
                snapshot.parent.mkdir(exist_ok=True)
                snapshot.write_text(f"48 96 0.75\nV{bridge.PROTO} 1 1 0 111 -\n")
                await call("stage_sheet",project=key,sheet=1)
                assert key in await call("queue_status")
                await call("cancel_pending")
                await call("diagnostics")
                await call("check_updates",automatic=False)
                await call("support_report")
                await call("tracked_imports")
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
                await call("validate_job",project=u,sheet=1)
                for name,args,row in [("stage_profile",dict(side="outside",depth_inches=.125),"PROFILE_OUTSIDE 0 .25"),
                                      ("stage_pocket",dict(depth_inches=.25),"DADO .25 .25"),
                                      ("stage_drilling",{},"SHELF_PIN_5MM .393701 .196850")]:
                    snapshot.write_text(f"48 96 0.75\nV{bridge.PROTO} 1 0 1 222 {u}S1\n{row}\n")
                    await call(name,**args)
                    await call("cancel_pending")
                if bridge.PROTO=="4":
                    plan=await call("plan_toolpaths",project=u,sheet=1)
                    assert [g["count"] for g in plan["groups"]]==[76,4]
                    assert Path(plan["preview"]).is_file()
                    snapshot.write_text(f"48 96 0.75\nV4 1 1 0 111 -\n")
                    await call("stage_sheet",project=u,sheet=1)
                    _,*rows=(snapshot.parent/bridge.PENDING).read_text().splitlines()
                    await call("cancel_pending")
                    mapped=[f"id{i} {row}" for i,row in enumerate(rows)]
                    (snapshot.parent/"active-v4.txt").write_text("\n".join([f"{u}S1 48 96 .75 1",*mapped]))
                    snapshot.write_text(f"48 96 0.75\nV4 1 0 0 333 {u}S1\n")
                    assert (await call("wait_for_job",after=0,timeout_seconds=0))["sheet_key"]==f"{u}S1"
                    await call("stage_toolpaths",project=u,sheet=1,review_id=plan["review_id"])
                    assert "BATCH" in await call("queue_status")
                    await call("cancel_pending")
                    await call("undo_import",project=u,sheet=1,confirmed=True)
                    assert "UNDO" in await call("queue_status")
                    await call("cancel_pending")
                history=await call("execution_history")
                assert history
                token=(history[0] if isinstance(history,list) else history)["token"]
                (snapshot.parent/f"cancelled-{token}.txt").rename(snapshot.parent/bridge.RUNNING)
                await call("acknowledge_interruption",token=token,confirmed_host_closed=True)
                await call("shop_standards",standard="Test",settings={"fit":.005})
                custom=await call("design_cabinet",kind="upper",standard="Test",options={"doors":"overlay","blind_stop":1})
                await call("edit_cabinet",cabinet_id=custom["id"],changes={"width":26})
                await call("hardware_library")
                await call("hardware_boring",**ref,pattern="slide",positions_mm=[100],offsets_mm=[37,261])
                await call("joinery_feature",**ref,kind="mortise",x=1,y=1)
                await call("stock_inventory",add=[dict(width=48,height=96,thickness=.75)])
                job=await call("plan_kitchen",placements=[dict(cabinet_id=custom["id"])])
                assert Path(job["labels"]).is_file()
                await call("commit_stock",plan_id=job["id"],confirmed=True)
                await call("material_library",profile="Birch",settings={"thickness":.73,"fit":.005})
                dr=await call("design_cabinet",kind="drawer",options={"slide_pattern":"slide"})
                sk=await call("design_cabinet",kind="sink",material_profile="Birch",options={"doors":"overlay","door_style":"shaker"})
                positions=[dict(cabinet_id=dr["id"],z=30),dict(cabinet_id=sk["id"],angle=180)]
                check=await call("check_clearances",placements=positions)
                assert check["clearance_warnings"]
                planned=await call("plan_kitchen",placements=positions)
                assert planned["clearance_warnings"]==check["clearance_warnings"]
                board=await call("design_cutting_board")
                assert board["contours"]==4 and board["open_contours"]==0
                rev=await call("edit_vectors",drawing_id=board["drawing_id"],changes={"groove_width":.25})
                assert (await call("drawing_recipe",drawing_id=rev["drawing_id"]))["groove_width"]==.25
                for ext in ("svg","dxf"):
                    (inbox/("board."+ext)).write_bytes(Path(board[ext]).read_bytes())
                    art=await call("import_artwork",filename="board."+ext,width=12,height=18)
                    assert art["contours"]==4
                await call("design_vectors",width=12,height=6,shapes=[
                    dict(id="Note",kind="text",x=1,y=2,height=1,text="Maple"),
                    dict(id="Curve",kind="path",d="M1 2 Q3 4 5 2 A1 1 0 0 1 7 2")])
                assert names==called,names-called
                print("Verified",len(names),"MCP tools")
if __name__=="__main__": asyncio.run(verify())
