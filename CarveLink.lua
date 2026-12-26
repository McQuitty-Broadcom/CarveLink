-- VECTRIC LUA SCRIPT
-- CarveLink 0.3 | Thomas McQuitty | MIT
local function stop(message)
  DisplayMessageBox("CarveLink: "..message)
  return false
end

local function verify_job(job)
  local single=job.IsSingleSided
  if type(single)~="boolean" then single=job:IsSingleSided() end
  return single and not job:IsWrappedModel() and math.abs(job.MinX)<0.00001 and math.abs(job.MinY)<0.00001
end

local function inspect(job,dir,scale)
  local ok,datum=pcall(verify_job,job)
  datum=ok and datum
  local layers=job.LayerManager
  local pos=layers:GetHeadPosition()
  local blank=true
  while pos do
    local layer
    layer,pos=layers:GetNext(pos)
    if not layer.IsSystemLayer and not layer.IsEmpty then blank=false end
  end
  local size=string.format("%.6f %.6f %.6f",job.XLength/scale,job.YLength/scale,MaterialBlock().Thickness/scale)
  local selected={}
  local sel=job.Selection
  pos=sel:GetHeadPosition()
  local ids={}
  while pos do
    local obj
    obj,pos=sel:GetNext(pos)
    local b=obj:GetBoundingBox()
    local layer=layers:GetLayerWithId(obj.LayerId)
    table.insert(selected,{box=b,layer=layer.Name})
    table.insert(ids,obj.Id:AsString()..layer.Name..string.format("%.6f,%.6f,%.6f,%.6f",b.MinX,b.MinY,b.MaxX,b.MaxY))
  end
  table.sort(ids)
  local paths={}
  local mgr=ToolpathManager()
  pos=mgr:GetHeadPosition()
  while pos do
    local path
    path,pos=mgr:GetNext(pos)
    table.insert(paths,path.Name)
    blank=false
  end
  local text=job.Name..size..scale..table.concat(ids,";")..table.concat(paths,";")
  local sig=7
  for i=1,#text do sig=(sig*131+text:byte(i))%2147483647 end
  sig=string.format("%d",sig)
  local out=assert(io.open(dir.."job-v3.txt","w"))
  out:write(size,"\nV3 ",datum and "1" or "0"," ",blank and "1" or "0"," ",#selected," ",sig,"\n")
  for _,name in ipairs(paths) do out:write(name,"\n") end
  out:close()
  return datum,blank,selected,sig
end

local function run()
  local job=VectricJob()
  if not job.Exists then return stop("Open a job first.") end
  local dir=os.getenv("LOCALAPPDATA").."/CarveLink/"
  local path=dir.."pending-v3.txt"
  local scale=job.InMM and 25.4 or 1
  local datum,blank,selected,sig=inspect(job,dir,scale)
  local file=io.open(path,"r")
  if not file then return stop("Inspection saved. No pending 0.3 request.") end
  local data=file:read("*a")
  file:close()
  local header,body=data:match("^([^\n]+)\n(.*)$")
  local expiry,token,request=(header or ""):match("^(%d+) (%x+) (.+)$")
  if not expiry or os.time()>tonumber(expiry) then return stop("Expired or malformed. Cancel and restage.") end
  if not datum then return stop("Use a single-sided flat job with lower-left datum and zero offset.") end
  local function claim()
    if os.time()>tonumber(expiry) then return false end
    local current=io.open(path,"r")
    if not current then return false end
    local same=current:read("*a")==data
    current:close()
    if not same then return false end
    local claimed=dir.."applied-"..token..".txt"
    if not os.rename(path,claimed) then return false end
    local f=assert(io.open(claimed,"r"))
    same=f:read("*a")==data
    f:close()
    if same then os.remove(claimed) end
    return same
  end
  local kind,side,depth,dia,expected=request:match("^(%u+) (%u+) ([%d.]+) ([%d.]+) (%d+)$")
  if kind then
    local cut=tonumber(depth)*scale
    local diameter=tonumber(dia)
    if sig~=expected or #selected==0 then return stop("Job or selection changed. Cancel and inspect again.") end
    if cut<=0 or cut>=MaterialBlock().Thickness then return stop("Only partial depths smaller than stock.") end
    if kind~="PROFILE" and kind~="POCKET" and kind~="DRILL" then return false end
    for _,item in ipairs(selected) do
      local layer=item.layer
      local b=item.box
      if kind=="DRILL" and (math.abs((b.MaxX-b.MinX)/scale-diameter)>.0001 or math.abs((b.MaxY-b.MinY)/scale-diameter)>.0001) then
        return stop("Drill diameter mismatch.")
      end
      local ops={DADO="POCKET",RABBET="POCKET",HINGE_35MM="POCKET",DOGBONE="POCKET",SHELF_PIN_5MM="DRILL",PROFILE_OUTSIDE="PROFILE",PROFILE_INSIDE="PROFILE",REFERENCE="NONE"}
      if (ops[layer] and ops[layer]~=kind) or (layer=="PROFILE_OUTSIDE" and side~="OUTSIDE") or (layer=="PROFILE_INSIDE" and side~="INSIDE") then
        return stop("Selected layer does not match operation.")
      end
    end
    DisplayMessageBox(kind.." "..side.." on "..#selected.." vectors, "..depth.." in deep. Verify selection and choose tool or cancel.")
    local tool=ToolDatabase():SelectTool()
    if not tool then return false end
    if tool.ToolType~=(kind=="DRILL" and Tool.THROUGH_DRILL or Tool.END_MILL) then return stop("Wrong tool type.") end
    if diameter>0 and math.abs(tool.ToolDia/(tool.InMM and 25.4 or 1)-diameter)>.0001 then return stop("Wrong tool diameter.") end
    local mgr=ToolpathManager()
    local name="CarveLink "..kind.." "..side.." "..depth
    local pos,selector=ToolpathPosData(),GeometrySelector()
    local result
    if kind=="PROFILE" then
      local modes={OUTSIDE=ProfileParameterData.PROFILE_OUTSIDE,INSIDE=ProfileParameterData.PROFILE_INSIDE,ON=ProfileParameterData.PROFILE_ON}
      if not modes[side] then return false end
      local p=ProfileParameterData()
      p.StartDepth=0
      p.CutDepth=cut
      p.ProfileSide=modes[side]
      p.UseTabs=false
      if not claim() then return false end
      result=mgr:CreateProfilingToolpath(name,tool,p,RampingData(),LeadInOutData(),pos,selector,true,true)
    elseif kind=="POCKET" then
      local p=PocketParameterData()
      p.StartDepth=0
      p.CutDepth=cut
      p.Allowance=0
      p.DoRaster=false
      if not claim() then return false end
      result=mgr:CreatePocketingToolpath(name,tool,nil,p,pos,selector,true,true)
    else
      local p=DrillParameterData()
      p.StartDepth=0
      p.CutDepth=cut
      if not claim() then return false end
      result=mgr:CreateDrillingToolpath(name,tool,p,pos,selector,true,true)
    end
    if not result then return stop("Calculation failed. Inspect before restaging.") end
    inspect(job,dir,scale)
    DisplayMessageBox("Preview the new toolpath and verify feeds, depths and workholding.")
    return true
  end
  local key,w,h,t,count=request:match("^(%w+) ([%d.]+) ([%d.]+) ([%d.]+) (%d+)$")
  if not key or math.abs(job.XLength/scale-tonumber(w))>.0001 or math.abs(job.YLength/scale-tonumber(h))>.0001 or math.abs(MaterialBlock().Thickness/scale-tonumber(t))>.0001 then
    return stop("Check sheet width, height and thickness.")
  end
  if not blank then return stop("Use a new blank job without vectors or toolpaths.") end
  local shapes={}
  for line in body:gmatch("[^\n]+") do
    local op,coords=line:match("^([A-Z0-9_]+) (.+)$")
    if not op then return false end
    local c=Contour(0)
    local n,first,last=0,nil,nil
    for word in coords:gmatch("%S+") do
      local x,y=word:match("^(%d+%.%d+),(%d+%.%d+)$")
      if not x or tonumber(x)>tonumber(w) or tonumber(y)>tonumber(h) then return stop("Invalid vertex.") end
      local p=Point2D(tonumber(x)*scale,tonumber(y)*scale)
      if n==0 then c:AppendPoint(p) first=word else c:LineTo(p) end
      last=word
      n=n+1
    end
    if first~=last or n<4 or n>10000 or #shapes>=2000 then return stop("Invalid contour.") end
    table.insert(shapes,{layer=op,obj=CreateCadContour(c)})
  end
  if #shapes==0 or #shapes~=tonumber(count) or not claim() then return stop("Incomplete or changed request.") end
  for _,shape in ipairs(shapes) do job.LayerManager:GetLayerWithName(shape.layer):AddObject(shape.obj,true) end
  job:Refresh2DView()
  inspect(job,dir,scale)
  DisplayMessageBox("CarveLink added "..#shapes.." vectors for "..key..". Check layers and dimensions.")
  return true
end

function main(script_path)
  local ok,result=pcall(run)
  if not ok then return stop(tostring(result)) end
  return result
end
