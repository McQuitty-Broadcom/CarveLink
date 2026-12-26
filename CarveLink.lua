-- VECTRIC LUA SCRIPT
-- CarveLink 0.6.0 | Thomas McQuitty | MIT
local protocol="4"
local dir=os.getenv("LOCALAPPDATA").."/CarveLink/"
local pending=dir.."pending-v"..protocol..".txt"
local running=dir.."running-v"..protocol..".txt"
local active=dir.."active-v"..protocol..".txt"
local claimed=nil
local record=nil
local kinds={PILOT="DRILL",DOWEL="DRILL",MORTISE="POCKET",PROFILE_OUTSIDE="PROFILE",DADO="POCKET",RABBET="POCKET",HINGE_35MM="POCKET",SHELF_PIN_5MM="DRILL"}
local function read(path)
  local f=io.open(path,"r")
  if not f then return nil end
  local data=f:read("*a")
  f:close()
  return data
end
local function write(path,text)
  local f=assert(io.open(path,"w"))
  assert(f:write(text))
  assert(f:close())
end
local function verify_job(job)
  local single=job.IsSingleSided
  if type(single)~="boolean" then single=job:IsSingleSided() end
  return single and not job:IsWrappedModel() and math.abs(job.MinX)<.00001 and math.abs(job.MinY)<.00001
end
local function parse(line)
  local op,z,d,xy=line:match("^(%w[%w_]*) ([%d.]+) ([%d.]+) (.+)$")
  assert(kinds[op] and tonumber(z) and tonumber(d) and tonumber(d)>0,"Invalid operation")
  return {op=op,z=tonumber(z),d=tonumber(d),xy=xy}
end
-- Some Vectric versions expose a raw UUID rather than luaUUID.
local function identity(obj)
  local ok,id=pcall(function() return obj.Id:AsString() end)
  if not ok then
    ok,id=pcall(function()
      local wrapper=luaUUID()
      wrapper:SetId(obj.Id)
      return wrapper:AsString()
    end)
  end
  if ok and type(id)=="string" and id~="" then return id end
  local tagged,value=pcall(function() return obj:GetString("CarveLinkVector","",false) end)
  if tagged and value and value~="" then return value end
  return "untracked"
end
local function stock_id(job,scale)
  return string.format("%.6f %.6f %.6f %.1f",job.XLength,job.YLength,MaterialBlock().Thickness,scale)
end
local function manifest(job,scale)
  record=nil
  local layers=job.LayerManager
  local pos=layers:GetHeadPosition()
  while pos and not record do
    local layer
    layer,pos=layers:GetNext(pos)
    if not layer.IsSystemLayer and not layer.IsEmpty then
      local p=layer:GetHeadPosition()
      while p and not record do
        local obj
        obj,p=layer:GetNext(p)
        local file=dir.."import-"..identity(obj):gsub("[^%w]","")..".txt"
        if read(file) then record=file end
      end
    end
  end
  if not record then return "-",{} end
  local text=read(record) or ""
  if read(active)~=text then write(active,text) end
  local key,size,body=text:match("^(%w+) ([^\n]+)\n(.*)$")
  if size~=stock_id(job,scale) then return "-",{} end
  local map={}
  for row in (body or ""):gmatch("[^\n]+") do
    local id,line=row:match("^(%S+) (.+)$")
    assert(id and not map[id],"Invalid import record")
    map[id]=parse(line)
  end
  return key or "-",map
end
local function outline(obj,scale)
  local contour=obj:GetContour()
  local pos=contour:GetHeadPosition()
  local xy={}
  local function fmt(p) return string.format("%.6f,%.6f",p.x/scale,p.y/scale) end
  while pos do
    local span
    span,pos=contour:GetNext(pos)
    if not span.IsLineType then return nil end
    local start=fmt(span.StartPoint2D)
    if #xy==0 then xy[1]=start elseif xy[#xy]~=start then return nil end
    xy[#xy+1]=fmt(span.EndPoint2D)
  end
  return table.concat(xy," ")
end
local function match(obj,layer,map,scale)
  local id=identity(obj)
  local m=map[id]
  if not m or m.op~=layer.Name or outline(obj,scale)~=m.xy then return nil end
  m.obj=obj
  m.layer=layer
  m.id=id
  return m
end
local function inspect(job,scale)
  local ok,datum=pcall(verify_job,job)
  datum=ok and datum
  local key,map=manifest(job,scale)
  local layers=job.LayerManager
  local pos=layers:GetHeadPosition()
  local blank=true
  while pos do
    local layer
    layer,pos=layers:GetNext(pos)
    if not layer.IsSystemLayer and not layer.IsEmpty then blank=false end
  end
  local paths={}
  local mgr=ToolpathManager()
  pos=mgr:GetHeadPosition()
  while pos do
    local path
    path,pos=mgr:GetNext(pos)
    paths[#paths+1]=path.Name:gsub("[\r\n]"," ")
    blank=false
  end
  local size=string.format("%.6f %.6f %.6f",job.XLength/scale,job.YLength/scale,MaterialBlock().Thickness/scale)
  local selected,ids,rows={},{},{}
  local sel=job.Selection
  pos=sel:GetHeadPosition()
  while pos do
    local obj
    obj,pos=sel:GetNext(pos)
    local m=nil
    local ok,layer=pcall(function() return layers:GetLayerWithId(obj.LayerId) end)
    if ok and layer then
      m=match(obj,layer,map,scale)
    else
      local layerpos=layers:GetHeadPosition()
      while layerpos and not m do
        layer,layerpos=layers:GetNext(layerpos)
        if not layer.IsSystemLayer then
          local objpos=layer:GetHeadPosition()
          while objpos and not m do
            local member
            member,objpos=layer:GetNext(objpos)
            if identity(member)==identity(obj) then m=match(obj,layer,map,scale) end
          end
        end
      end
    end
    selected[#selected+1]=m or {}
    ids[#ids+1]=identity(obj)..(m and m.xy or "?")
    rows[#rows+1]=m and string.format("%s %.6f %.6f",m.op,m.z,m.d) or "UNKNOWN 0 0"
  end
  table.sort(ids)
  local layer_id=""
  pcall(function() layer_id=identity(job.LayerManager.ActiveLayer) end)
  local text=job.Name..layer_id..(record or "")..size..scale..table.concat(ids,";")..table.concat(paths,";")
  local sig=7
  for i=1,#text do sig=(sig*131+text:byte(i))%2147483647 end
  sig=string.format("%d",sig)
  if blank then key="-" end
  local head=table.concat({"V"..protocol,datum and "1" or "0",blank and "1" or "0",#selected,sig,key}," ")
  for _,name in ipairs(paths) do rows[#rows+1]=name end
  write(dir.."job-v"..protocol..".txt",size.."\n"..head.."\n"..table.concat(rows,"\n"))
  return {datum=datum,blank=blank,sig=sig,selected=selected,key=key,map=map,paths=paths}
end
local function claim(data,token,expiry)
  assert(os.time()<=expiry and read(pending)==data,"Request expired or changed")
  assert(not read(running) and os.rename(pending,running),"Could not claim request")
  assert(read(running)==data,"Request changed. Review interrupted operation")
  claimed=token
end
local function validate(kind,side,z,d,items,scale)
  assert(#items>0 and z>=.0001 and z*scale<MaterialBlock().Thickness and d>0,"Check selection and blind depth")
  for _,m in ipairs(items) do
    assert(kinds[m.op]==kind and d==m.d,"Unrecognized geometry, operation or cutter")
    if kind=="PROFILE" then
      assert(side=="OUTSIDE" and z<=1,"Expected outside profile")
    else
      assert(z==m.z,"Depth differs from the schedule")
    end
    if kind=="DRILL" then
      assert(m.op~="SHELF_PIN_5MM" or math.abs(d*25.4-5)<.0001,"Expected 5 mm pin markers")
    end
  end
end
local function choose(kind,side,z,d,items)
  DisplayMessageBox(string.format("%s %s on %d vectors. Depth %.6f in. Diameter %.6f in. Verify feeds, units and depth. Choose a tool to approve or cancel.",kind,side,#items,z,d))
  local tool=ToolDatabase():SelectTool()
  assert(tool,"Tool selection cancelled")
  local expected=kind=="DRILL" and Tool.THROUGH_DRILL or Tool.END_MILL
  assert(expected and tool.ToolType==expected,"Wrong tool type")
  assert(math.abs(tool.ToolDia/(tool.InMM and 25.4 or 1)-d)<=.0001,"Wrong tool diameter")
  return tool
end
local function calculate(kind,name,z,tool,scale)
  local mgr=ToolpathManager()
  local pos,selector=ToolpathPosData(),GeometrySelector()
  local p
  if kind=="PROFILE" then
    p=ProfileParameterData()
    p.ProfileSide=ProfileParameterData.PROFILE_OUTSIDE
    p.UseTabs=false
  elseif kind=="POCKET" then
    p=PocketParameterData()
    p.Allowance=0
    p.DoRaster=false
  else
    p=DrillParameterData()
  end
  p.StartDepth=0
  p.CutDepth=z*scale
  local result
  if kind=="PROFILE" then
    result=mgr:CreateProfilingToolpath(name,tool,p,RampingData(),LeadInOutData(),pos,selector,true,true)
  elseif kind=="POCKET" then
    result=mgr:CreatePocketingToolpath(name,tool,nil,p,pos,selector,true,true)
  else
    result=mgr:CreateDrillingToolpath(name,tool,p,pos,selector,true,true)
  end
  assert(result,"Calculation failed. Check for partial results before restaging")
end
local function insert(job,scale,state,request,body,take)
  local key,w,h,t,count,expected=request:match("^SHEET (%w+) ([%d.]+) ([%d.]+) ([%d.]+) (%d+) (%d+)$")
  assert(key and math.abs(job.XLength/scale-tonumber(w))<=.0001 and math.abs(job.YLength/scale-tonumber(h))<=.0001
    and math.abs(MaterialBlock().Thickness/scale-tonumber(t))<=.0001,"Check sheet width, height and thickness")
  assert(state.blank and #state.selected==0 and state.sig==expected,"Reinspect a matching blank job")
  local shapes={}
  for line in body:gmatch("[^\n]+") do
    local m=parse(line)
    local c=Contour(0)
    local n,first,last=0,nil,nil
    for word in m.xy:gmatch("%S+") do
      local x,y=word:match("^(%d+%.%d+),(%d+%.%d+)$")
      assert(x and tonumber(x)<=tonumber(w) and tonumber(y)<=tonumber(h),"Invalid vertex")
      local p=Point2D(tonumber(x)*scale,tonumber(y)*scale)
      if n==0 then c:AppendPoint(p) first=word else c:LineTo(p) end
      last=word
      n=n+1
    end
    assert(first==last and n>=4 and n<=10000 and #shapes<2000,"Invalid contour")
    shapes[#shapes+1]={layer=m.op,obj=CreateCadContour(c),line=line}
  end
  assert(#shapes>0 and #shapes==tonumber(count),"Incomplete sheet")
  take()
  local records={key.." "..stock_id(job,scale)}
  local added={}
  local file
  local ok,err=pcall(function()
    for _,shape in ipairs(shapes) do
      local layer=job.LayerManager:GetLayerWithName(shape.layer)
      if shape.obj.SetString then shape.obj:SetString("CarveLinkVector",claimed.."v"..#records) end
      layer:AddObject(shape.obj,true)
      added[#added+1]={layer=layer,obj=shape.obj}
      local id=identity(shape.obj)
      assert(id~="untracked","Cannot identify imported vector")
      if not file then file=dir.."import-"..id:gsub("[^%w]","")..".txt" end
      records[#records+1]=id.." "..shape.line
    end
    write(file,table.concat(records,"\n"))
    write(active,table.concat(records,"\n"))
  end)
  if not ok then
    local remaining=0
    for i=#added,1,-1 do
      local a=added[i]
      local removed,result=pcall(function() return a.layer:RemoveObject(a.obj) end)
      if not removed or not result then remaining=remaining+1 end
    end
    if file and remaining==0 then os.remove(file) end
    job:Refresh2DView()
    error(tostring(err)..(remaining==0 and " - rolled back" or " - incomplete rollback, inspect drawing"))
  end
  job:Refresh2DView()
  return "Imported "..#shapes.." vectors for "..key..". Check layers and dimensions."
end
-- A batch owns the complete imported sheet. Reject edits and unrelated objects.
local function collect(job,state,scale)
  local items,seen={},{}
  local layers=job.LayerManager
  local pos=layers:GetHeadPosition()
  while pos do
    local layer
    layer,pos=layers:GetNext(pos)
    if not layer.IsSystemLayer then
      local p=layer:GetHeadPosition()
      while p do
        local obj
        obj,p=layer:GetNext(p)
        local m=match(obj,layer,state.map,scale)
        assert(m and not seen[m.id],"Unexpected, duplicate or edited geometry")
        seen[m.id]=true
        items[#items+1]=m
      end
    end
  end
  for id,_ in pairs(state.map) do assert(seen[id],"Missing imported vector") end
  assert(#items>0,"No matching vectors")
  return items
end
local function ready(job,scale,key,sig)
  local state=inspect(job,scale)
  assert(state.datum and state.key==key and state.sig==sig and #state.paths==0
    and #state.selected==0,"Inspect the unchanged import with no selection or paths")
  return collect(job,state,scale)
end
local function groups_for(body,items,scale)
  local groups,assigned={},{}
  for line in body:gmatch("[^\n]+") do
    local op,z,d,n=line:match("^([%w_]+) ([%d.]+) ([%d.]+) (%d+)$")
    local kind=kinds[op]
    local side=({DRILL="ON",POCKET="INSIDE",PROFILE="OUTSIDE"})[kind]
    local g={op=op,kind=kind,side=side,z=tonumber(z),d=tonumber(d),items={}}
    for _,m in ipairs(items) do
      if op==m.op and (kind=="PROFILE" or m.z==g.z) and g.d==m.d then
        assert(not assigned[m.id],"Duplicate group")
        assigned[m.id]=true
        g.items[#g.items+1]=m
      end
    end
    assert(#g.items==tonumber(n),"Group size mismatch")
    validate(kind,side,g.z,g.d,g.items,scale)
    groups[#groups+1]=g
  end
  for _,m in ipairs(items) do
    assert(assigned[m.id] or m.op=="PROFILE_OUTSIDE","Missing feature group")
  end
  return groups
end
local function batch(job,scale,request,body,take,token)
  local key,sig,n=request:match("^BATCH (%w+) (%d+) (%d+)$")
  local groups=groups_for(body,ready(job,scale,key,sig),scale)
  assert(#groups==tonumber(n) and #groups>0 and #groups<=32,"Incomplete plan")
  local tools={}
  for i,g in ipairs(groups) do
    tools[i]=choose(g.kind,g.side.." "..g.op.." ("..i.."/"..n..")",g.z,g.d,g.items)
  end
  groups=groups_for(body,ready(job,scale,key,sig),scale)
  local progress=dir.."progress-"..token..".txt"
  local sel=job.Selection
  take()
  local ok,err=pcall(function()
    write(progress,"0")
    for i,g in ipairs(groups) do
      sel:Clear()
      local expected={}
      for _,m in ipairs(g.items) do
        sel:Add(m.obj,true,true)
        expected[m.id]=true
      end
      sel:GroupSelectionFinished()
      local p=sel:GetHeadPosition()
      while p do
        local obj
        obj,p=sel:GetNext(p)
        local id=identity(obj)
        assert(expected[id],"Selection changed")
        expected[id]=nil
      end
      assert(not next(expected),"Missing selected vectors")
      calculate(g.kind,"CarveLink "..i.." "..g.op.." "..token:sub(1,8),g.z,tools[i],scale)
      write(progress,tostring(i))
    end
  end)
  sel:Clear()
  if not ok then
    inspect(job,scale)
    error(tostring(err)..". Check partial toolpaths before retrying.")
  end
  return "Calculated "..#groups.." groups. Inspect the native preview and verify settings."
end
local function undo(job,scale,request,take)
  local key,sig=request:match("^UNDO (%w+) (%d+)$")
  local items=ready(job,scale,key,sig)
  take()
  for _,m in ipairs(items) do
    assert(m.layer:RemoveObject(m.obj),"Removal incomplete. Inspect the job.")
  end
  if record then assert(os.remove(record)) end
  os.remove(active)
  job:Refresh2DView()
  return "Removed "..#items.." imported vectors. Empty layers remain."
end
local function run()
  local job=VectricJob()
  assert(job.Exists,"Open a job first")
  local scale=job.InMM and 25.4 or 1
  local state=inspect(job,scale)
  local data=read(pending)
  if not data then return false,"Inspection saved. No pending request." end
  local header,body=data:match("^([^\n]+)\n(.*)$")
  local expiry,token,request=(header or ""):match("^(%d+) (%x+) (.+)$")
  assert(expiry and #token==32 and os.time()<=tonumber(expiry),"Expired or malformed. Cancel and restage")
  assert(state.datum,"Use a flat single-sided lower-left job with zero offset")
  local function take() claim(data,token,tonumber(expiry)) end
  local message
  if request:match("^SHEET ") then
    message=insert(job,scale,state,request,body,take)
  elseif request:match("^BATCH ") then
    message=batch(job,scale,request,body,take,token)
  elseif request:match("^UNDO ") then
    message=undo(job,scale,request,take)
  else
    local kind,side,z,d,sig=request:match("^(%u+) (%u+) ([%d.]+) ([%d.]+) (%d+)$")
    assert(sig==state.sig,"Job or selection changed")
    z,d=tonumber(z),tonumber(d)
    validate(kind,side,z,d,state.selected,scale)
    local tool=choose(kind,side,z,d,state.selected)
    local current=inspect(job,scale)
    assert(current.sig==sig and current.datum,"Reinspect after changes")
    validate(kind,side,z,d,current.selected,scale)
    take()
    calculate(kind,"CarveLink "..kind.." "..token:sub(1,8),z,tool,scale)
    message="Preview the new toolpath and check all settings."
  end
  inspect(job,scale)
  return true,message
end
function main(script_path)
  claimed=nil
  local ok,result,msg=pcall(run)
  if not ok then
    pcall(write,dir.."error-"..(claimed or tostring(os.time()))..".txt",tostring(result))
    pcall(function()
      local job=VectricJob()
      if job.Exists then inspect(job,job.InMM and 25.4 or 1) end
    end)
  end
  if claimed then
    local label=ok and result and "done" or "failed"
    if not os.rename(running,dir..label.."-"..claimed..".txt") then
      DisplayMessageBox("Check the operation and execution history before continuing.")
      return false
    end
  end
  DisplayMessageBox("CarveLink: "..tostring(ok and msg or result))
  return ok and result or false
end
