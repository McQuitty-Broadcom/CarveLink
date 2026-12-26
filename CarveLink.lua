-- VECTRIC LUA SCRIPT
-- CarveLink | Thomas McQuitty | MIT
function main(script_path)
  local job = VectricJob()
  if not job.Exists then DisplayMessageBox("Open a job first.") return false end
  local path = os.getenv("LOCALAPPDATA") .. "/CarveLink/pending.txt"
  local function report()
    local out = io.open(os.getenv("LOCALAPPDATA") .. "/CarveLink/job.txt", "w")
    if not out then return end
    local scale = job.InMM and 25.4 or 1
    out:write(string.format("%.6f %.6f %.6f\n",job.XLength/scale,job.YLength/scale,MaterialBlock().Thickness/scale))
    local manager = ToolpathManager()
    local pos = manager:GetHeadPosition()
    while pos do
      local item
      item,pos = manager:GetNext(pos)
      out:write(item.Name .. "\n")
    end
    out:close()
  end
  local ok,err = pcall(report)
  if not ok then DisplayMessageBox("Job report: " .. tostring(err)) end
  local file = io.open(path, "r")
  if not file then DisplayMessageBox("No pending sheet. Job inspection complete.") return false end
  local header = file:read("*l")
  local side,depth = string.match(header or "", "^PROFILE (%u+) ([%d.]+)$")
  if side then
    file:close()
    local modes = {OUTSIDE=ProfileParameterData.PROFILE_OUTSIDE, INSIDE=ProfileParameterData.PROFILE_INSIDE, ON=ProfileParameterData.PROFILE_ON}
    local cut = tonumber(depth) * (job.InMM and 25.4 or 1)
    if not modes[side] or cut <= 0 or cut >= MaterialBlock().Thickness or job.Selection.IsEmpty then
      DisplayMessageBox("Select vectors and specify a partial depth smaller than the stock.")
      return false
    end
    DisplayMessageBox("CarveLink " .. side .. " profile, depth " .. depth .. " inches. Select an end mill or cancel.")
    local tool = ToolDatabase():SelectTool()
    if not tool then return false end
    if tool.ToolType ~= Tool.END_MILL then DisplayMessageBox("Choose an end mill.") return false end
    local params = ProfileParameterData()
    params.StartDepth = 0
    params.CutDepth = cut
    params.ProfileSide = modes[side]
    params.UseTabs = false
    local result = ToolpathManager():CreateProfilingToolpath("CarveLink " .. side .. " " .. depth,tool,params,RampingData(),LeadInOutData(),ToolpathPosData(),GeometrySelector(),true,true)
    if not result then return false end
    os.remove(path)
    report()
    DisplayMessageBox("Preview the new profile in VCarve and verify the tool and settings.")
    return true
  end
  local key,w,h,t = string.match(header or "", "^(%w+) ([%d.]+) ([%d.]+) ([%d.]+)$")
  local scale = job.InMM and 25.4 or 1
  if not key or math.abs(job.XLength-tonumber(w)*scale)>0.01 or
     math.abs(job.YLength-tonumber(h)*scale)>0.01 or
     math.abs(MaterialBlock().Thickness-tonumber(t)*scale)>0.01 then
    file:close()
    DisplayMessageBox("Check sheet width, height and thickness in inches: " .. (header or "?"))
    return false
  end
  local shapes = {}
  for line in file:lines() do
    local c = Contour(0)
    local n = 0
    for x,y in line:gmatch("([%d.]+),([%d.]+)") do
      local p = Point2D(tonumber(x)*scale,tonumber(y)*scale)
      if n == 0 then c:AppendPoint(p) else c:LineTo(p) end
      n = n + 1
    end
    if n < 4 or n > 10000 or #shapes >= 2000 then file:close() return false end
    table.insert(shapes,CreateCadContour(c))
  end
  file:close()
  if #shapes == 0 then return false end
  local layer = job.LayerManager:GetLayerWithName("CarveLink " .. key)
  for _,shape in ipairs(shapes) do layer:AddObject(shape,true) end
  job:Refresh2DView()
  os.remove(path)
  DisplayMessageBox("CarveLink added " .. #shapes .. " outlines. Check placement before machining.")
  return true
end
