--------------------------------------------------------------------------------
-- Questie's icons from the Questie that draws them all on one shared layer (its PRs 8769, 8770 and 8772, #773).
--
-- Until then each icon was a pin of its own on Blizzard's map, placed by a HandlePin Extras.lua wraps. Now one
-- pin holds them all, HandlePin is gone and the list of icons is Questie's own. On the usual map OpenMap asks
-- for what it needs through Questie.API: where each zone lies on the map underneath, how far round it icons
-- show, and the level they're drawn at. The own view in a fight and the controller's view aren't on Blizzard's
-- map, and Questie.API has nothing for that yet: there the icons are read from Questie's pin module
-- (EnumerateRegisteredWorldMapIcons) and put on OpenMap's view, as they were. Every read is guarded: a Questie
-- without one of these leaves its icons off those views, nothing else.
--------------------------------------------------------------------------------

local _, ns = ...
local S = ns.MapStitch
local mod = ns:GetModule("worldmap")

local NEAR = 0.5                -- how far round the map underneath (its widths) icons show (Extras.lua's)
local VIEW_NEAR = 1.5           -- ... and round the view, out to this many times its half-size (Extras.lua's)
local ICONS_ABOVE = 5           -- OpenMap's icon sets' levels over S.iconLevel, at the most (Extras.lua's)
local QUEST_OVER = 4            -- Questie's quest icons start this many levels over the base, its townsfolk on it
local MOST_LEVEL = 8992         -- the highest base Questie takes

local map
local lib                       -- Questie's pin module, once it's one with a shared layer
local zones                     -- every map under the world's: { mapID ... }
local placed = {}               -- the maps the zones have been placed on: mapID -> true
local host, box                 -- the map the box is set on, and the box: { x0, y0, x1, y1 }
local level, lowLevel           -- the base levels asked for (quest icons', townsfolk's), or nil
local failed                    -- Questie.API raised an error: left alone till the next reload

local CALLS = { "SetWorldMapZoneTransform", "SetWorldMapViewport", "ClearWorldMapViewport", "SetWorldMapIconBaseFrameLevel" }
local found                     -- Questie.API, once it has them all
local function Api()
	if found then return found end
	local api = type(_G.Questie) == "table" and _G.Questie.API
	if type(api) ~= "table" then return end
	for _, name in ipairs(CALLS) do
		if type(api[name]) ~= "function" then return end
	end
	found = api
	return api
end

-- whether a copy of the pins library is the Questie with a shared layer, and OpenMap can ask it for its places
function mod.QuestieShared(pins)
	return type(pins) == "table" and type(pins.worldmapProvider) == "table"
		and type(pins.worldmapProvider.HandlePin) ~= "function" and type(pins.worldmapPins) ~= "table"
		and Api() ~= nil
end

-- a library's icons, icon -> its data (read only), or nil: the table it shows, else the one its iterator walks
function mod.PinRegistry(pins)
	if type(pins) ~= "table" then return end
	if type(pins.worldmapPins) == "table" then return pins.worldmapPins end
	if type(pins.EnumerateRegisteredWorldMapIcons) ~= "function" then return end
	local ok, _, list = pcall(pins.EnumerateRegisteredWorldMapIcons)
	if ok and type(list) == "table" then return list end
end

-- an icon about to be put on a view of OpenMap's: off the shared layer first, or the layer goes on sizing and
-- placing it there. (Questie leaves it hidden, unscaled, on UIParent.) Whether it was on a shared layer's Questie
function mod.TakeSharedIcon(pins, icon)
	if type(pins) ~= "table" or type(pins.worldmapPins) == "table" then return false end
	local provider = pins.worldmapProvider
	if type(provider) ~= "table" or type(provider.RemovePinByIcon) ~= "function" then return false end
	return (pcall(provider.RemovePinByIcon, provider, icon))
end

-- the icons taken, back on Questie's layer: it places every icon again, now or as the map next opens
function mod.GiveBackSharedIcons()
	local provider = lib and lib.worldmapProvider
	if not provider then return end
	provider.forceUpdate = true
	if map and map:IsShown() and type(provider.RefreshAllData) == "function" then
		pcall(provider.RefreshAllData, provider)
	end
end

-- the controller's view up (on() true): nothing on Questie's layer, which is on Blizzard's map under it
function mod.HoldSharedIcons(pins, on)
	if not mod.QuestieShared(pins) then return end
	local provider = pins.worldmapProvider
	if not provider.openmapPadView and type(provider.RefreshAllData) == "function" then
		provider.openmapPadView = true
		local Refresh = provider.RefreshAllData
		provider.RefreshAllData = function(self, ...)
			if on() then self.forceUpdate = true return end      -- (placed again once the view is gone)
			return Refresh(self, ...)
		end
	end
	if on() and type(provider.RemoveAllData) == "function" then pcall(provider.RemoveAllData, provider) end
end

-- the level Questie's order starts from, for an icon given a level on another view
function mod.QuestieBase() return level and level - 1 or 2015 end

-- each icon on the map now: fn(icon, the frame it's on)
function mod.EachSharedIcon(fn)
	if not lib or type(lib.EnumerateWorldMapIcons) ~= "function" then return end
	local ok, _, list = pcall(lib.EnumerateWorldMapIcons)
	if not ok or type(list) ~= "table" then return end
	for icon, layer in pairs(list) do fn(icon, layer) end
end

local function Ask(fn, ...)
	local ok, done = pcall(fn, ...)
	if not ok then failed = true end
	return ok and done
end

local function Zones()
	if zones then return zones end
	local list = C_Map.GetMapChildrenInfo(S.WORLD, nil, true)
	if type(list) ~= "table" or #list == 0 then return {} end
	zones = {}
	for _, info in ipairs(list) do zones[#zones + 1] = info.mapID end
	return zones
end

-- where each zone lies on map `id`, from the client's own map rectangles: asked once for each map
local function PlaceZones(api, id)
	if placed[id] then return end
	local l, r, t, b = S.Rect(id)
	if not l or r <= l or b <= t then return end
	local list = Zones()
	if #list == 0 then return end
	for _, zone in ipairs(list) do
		local zl, zr, zt, zb = S.Rect(zone)
		if zl and zr > zl and zb > zt then
			Ask(api.SetWorldMapZoneTransform, zone, id, (zl - l) / (r - l), (zt - t) / (b - t), (zr - zl) / (r - l), (zb - zt) / (b - t))
			if failed then return end
		end
	end
	placed[id] = true
end

-- the view on map `id`, `k` times its half-size each way
local function ViewBox(id, k)
	local u, v, hu, hv = mod.PinView()
	if not u then return end
	local x0, y0 = mod.FromWorld(id, u - hu * k, v - hv * k)
	local x1, y1 = mod.FromWorld(id, u + hu * k, v + hv * k)
	if ns.Safe.Finite(x0, y0, x1, y1) then return x0, y0, x1, y1 end
end

local function ClearBox(api)
	if host then Ask(api.ClearWorldMapViewport, host) end
	host, box = nil, nil
end

-- Questie told what the map shows now. Each new box has Questie look at every icon it has, so one is asked for
-- only as the map underneath changes or the view leaves the last one, which has room round it
local function Sync()
	if not lib or failed or not map then return end
	local api = Api()
	if not api or api.isReady == false then return end
	if (mod.OwnViewOn and mod.OwnViewOn()) or (mod.PadViewOn and mod.PadViewOn()) then return end
	if not (mod.IsStitched() and S.iconLevel) then
		if host then ClearBox(api) end
		if level then level = nil Ask(api.SetWorldMapIconBaseFrameLevel, nil) end
		return
	end
	-- (its quest icons over every icon of OpenMap's, #92 #393; its townsfolk under them all, over the art: a
	-- second level, Questie's PR 8791. A Questie without it takes the first for both)
	local want = math.min(MOST_LEVEL, math.max((S.artTop or 0) + 1, S.iconLevel + ICONS_ABOVE + 1 - QUEST_OVER))
	local low = math.min(want, (S.artTop or S.iconLevel) + 1)
	if (want ~= level or low ~= lowLevel) and Ask(api.SetWorldMapIconBaseFrameLevel, want, low) then level, lowLevel = want, low end
	local id = map:GetMapID()
	if not id then return end
	if id == S.WORLD then                                    -- (the whole world: Questie's own places are right)
		if host then ClearBox(api) end
		return
	end
	PlaceZones(api, id)
	if failed then return end
	local x0, y0, x1, y1 = ViewBox(id, 1)
	if host == id and box and (not x0 or (x0 >= box[1] and y0 >= box[2] and x1 <= box[3] and y1 <= box[4])) then return end
	if host and host ~= id then ClearBox(api) end
	x0, y0, x1, y1 = ViewBox(id, VIEW_NEAR)
	local b = { math.min(-NEAR, x0 or 0), math.min(-NEAR, y0 or 0), math.max(1 + NEAR, x1 or 1), math.max(1 + NEAR, y1 or 1) }
	if Ask(api.SetWorldMapViewport, id, b[1], b[2], b[3], b[4]) then host, box = id, b end
end
mod.SyncQuestieLayer = Sync

-- Extras.lua's, as it finds Questie's pin module
function mod.SetUpQuestieLayer(pins, worldMap)
	if lib == pins then Sync() return end
	local first = not lib
	lib, map = pins, worldMap
	if first then
		map:HookScript("OnShow", function() Sync() C_Timer.After(0, Sync) C_Timer.After(0.5, Sync) end)
		hooksecurefunc(map, "OnMapChanged", Sync)
		tinsert(S.viewHooks, Sync)
		local api = Api()
		if type(api.RegisterOnReady) == "function" then pcall(api.RegisterOnReady, function() Sync() end) end
	end
	Sync()
end
