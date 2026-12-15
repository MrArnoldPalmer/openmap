"""Questie's icons from the Questie that draws them on one shared layer (Map/QuestieLayer.lua, #773):
python -P tools/offline-test/questielayer.py

Questie's side is a small stand-in with the same calls. To run the same tests against Questie's own code, give
its folder (a checkout of Questie/Questie): QUESTIE_SRC=path python -P tools/offline-test/questielayer.py
"""
import os
from pathlib import Path
import re
import unittest

from lupa.lua51 import LuaRuntime

ROOT = Path(__file__).resolve().parents[2] / "OpenMap" / "Map"
QUESTIE = os.environ.get("QUESTIE_SRC")

# the game, as far as the files here touch it. The world: zone 1 is 0.4-0.5 across, zone 2 beside it, 0.5-0.6
GAME = r"""
tinsert = table.insert
function wipe(t) for k in pairs(t) do t[k] = nil end return t end
timers = {}
C_Timer = { After = function(_, fn) timers[#timers + 1] = fn end }
function NextFrame() local now = timers timers = {} for _, fn in ipairs(now) do fn() end end
function hooksecurefunc(t, name, fn)
	local orig = t[name]
	t[name] = function(...) local a = orig(...) fn(...) return a end
end
function InCombatLockdown() return fight end
function Frame(parent)
	local f = { parent = parent, shown = true, level = 1, scale = 1, strata = "MEDIUM", scripts = {}, w = 800, h = 600 }
	function f:GetParent() return self.parent end
	function f:SetParent(p) self.parent = p end
	function f:Show() self.shown = true end
	function f:Hide() self.shown = false end
	function f:IsShown() return self.shown end
	function f:SetScale(s) self.scale = s end
	function f:GetScale() return self.scale end
	function f:GetEffectiveScale() return 1 end
	function f:GetFrameLevel() return self.level end
	function f:SetFrameLevel(l) if not self.fixed then self.level = l end end
	function f:SetFixedFrameLevel(on) self.fixed = on end
	function f:HasFixedFrameLevel() return self.fixed or false end
	function f:GetFrameStrata() return self.strata end
	function f:SetFrameStrata(s) self.strata = s end
	function f:ClearAllPoints() self.point = nil end
	function f:SetPoint(...) self.point = { ... } end
	function f:SetAllPoints() end
	function f:GetWidth() return self.w end
	function f:GetHeight() return self.h end
	function f:GetSize() return self.w, self.h end
	function f:SetSize(w, h) self.w, self.h = w, h end
	function f:SetAlpha() end
	function f:GetChildren() end
	function f:IsMouseOver() return false end
	function f:EnableMouse() end
	function f:EnableMouseWheel() end
	function f:SetClipsChildren() end
	function f:RegisterEvent() end
	function f:UnregisterAllEvents() end
	function f:SetScript(k, fn) self.scripts[k] = fn end
	function f:HookScript(k, fn) local was = self.scripts[k] self.scripts[k] = function(...) if was then was(...) end fn(...) end end
	return f
end
CreateFrame = function(_, _, parent) return Frame(parent) end
UIParent = Frame()
Enum = { UIMapType = { World = 1, Continent = 2, Zone = 3, Dungeon = 4, Micro = 5 } }
C_Map = { GetMapChildrenInfo = function() return { { mapID = 1 }, { mapID = 2 }, { mapID = 3 } } end }
RECT = { [947] = { 0, 1, 0, 1 }, [1] = { 0.4, 0.5, 0.4, 0.5 }, [2] = { 0.5, 0.6, 0.4, 0.5 } }   -- (3: not in the world)

mapID = 1
sc = Frame()
sc.Child = Frame(sc)
sc.zoomLevels = {}
function sc:GetCanvasScale() return 1 end
function sc:GetCurrentScrollX() return 0.5 end
function sc:GetCurrentScrollY() return 0.5 end
map = Frame()
map.ScrollContainer, map.pinPools, map.providers = sc, {}, {}
function map:GetMapID() return mapID end
function map:GetCanvas() return sc.Child end
function map:GetCanvasScale() return 1 end
function map:GetCanvasZoomPercent() return 0 end
function map:GetGlobalPinScale() return 1 end
function map:AddDataProvider(p) self.providers[#self.providers + 1] = p end
function map:OnMapChanged() for _, p in ipairs(self.providers) do p:OnMapChanged() end end
function map:AcquirePin(template)
	acquired = (acquired or 0) + 1
	local pin = Frame(sc.Child)
	for k, v in pairs(lib.worldmapProviderPin) do pin[k] = v end
	function pin:GetMap() return map end
	self.layer = pin
	pin:OnAcquired()
	return pin
end
function map:EnumeratePinsByTemplate(t) return pairs(t == lib.worldmapPinTemplate and self.layer and { [self.layer] = true } or {}) end
function GoTo(id) mapID = id map:OnMapChanged() NextFrame() end
WorldMapFrame = map

S = { WORLD = 947, artTop = 2083, iconLevel = 2091, viewHooks = {}, IsBuilt = function() return true end }
function S.Rect(id) local r = RECT[id] if r then return r[1], r[2], r[3], r[4] end end
art, icons = Frame(sc.Child), Frame(sc.Child)
function S.Roots() return art, icons end
function S.Rehost() end
stitched, view = true, { 0.45, 0.45, 0.05, 0.05 }
mod = { own = { on = false }, db = {}, char = {} }
function mod.IsStitched() return stitched end
function mod.PinView() return view[1], view[2], view[3], view[4] end
function mod.FromWorld(id, u, v) local r = RECT[id] return (u - r[1]) / (r[2] - r[1]), (v - r[3]) / (r[4] - r[3]) end
function mod.OwnInput()
	return { View = function() return 0.45, 0.45, 8 end, PerPx = function() return 1e-4, 1e-4 end,
		CursorOffset = function() return 0, 0 end }
end
ns = { MapStitch = S, GetModule = function() return mod end, Safe = { Finite = function(...)
	for i = 1, select("#", ...) do local n = select(i, ...) if type(n) ~= "number" or n ~= n then return false end end return true end } }
function Look(u, v, hu, hv) view = { u, v, hu, hv } for _, fn in ipairs(S.viewHooks) do fn(u, v, hu, hv, 8) end NextFrame() end
"""

# Questie, as far as OpenMap asks it
STAND_IN = r"""
Questie = { API = { isReady = true }, db = { profile = {} } }
lib = { worldmapPinTemplate = "Questie-WorldMapLayer", worldmapProviderPin = {}, worldmapProvider = { forceUpdate = false } }
local list, on, rects, boxes, layer, last = {}, {}, {}, {}, nil, nil
local provider = lib.worldmapProvider
function lib.worldmapProviderPin:OnAcquired() layer = self end
local function Release(icon) on[icon] = nil icon:Hide() icon:ClearAllPoints() icon:SetParent(UIParent) icon:SetScale(1) end
local function Update(icon, d)
	local of = rects[mapID] and rects[mapID][d.uiMapID]
	local x, y
	if of then x, y = of[1] + d.mapX * of[3], of[2] + d.mapY * of[4] elseif d.uiMapID == mapID then x, y = d.mapX, d.mapY end
	local b = boxes[mapID] or { 0, 0, 1, 1 }
	if not (x and x >= b[1] and x <= b[3] and y >= b[2] and y <= b[4]) then if on[icon] then Release(icon) end return end
	if not layer then map:AcquirePin() end
	d.layerX, d.layerY = x, y
	if on[icon] then return end
	on[icon] = layer
	icon:SetParent(layer) icon:SetScale(1.1) icon:SetPoint("CENTER", layer, "TOPLEFT", x, -y) icon:Show()
end
local function Soon() C_Timer.After(0, function() scans = (scans or 0) + 1 for icon, d in pairs(list) do Update(icon, d) end end) end
function provider:RefreshAllData()
	if last == mapID and not self.forceUpdate then return end
	for icon, d in pairs(list) do Update(icon, d) end
	last, self.forceUpdate = mapID, false
end
provider.OnMapChanged = function(self) self:RefreshAllData() end
function provider:RemovePinByIcon(icon) if on[icon] then Release(icon) end end
function provider:RemoveAllData() for icon in pairs(on) do Release(icon) end self.forceUpdate = true end
function lib.EnumerateWorldMapIcons() return pairs(on) end
function lib.EnumerateRegisteredWorldMapIcons() return pairs(list) end
function lib:AddWorldMapIconMap(_, icon, id, x, y, flag)
	list[icon] = { uiMapID = id, mapX = x, mapY = y, worldMapShowFlag = flag or 0 }
	Update(icon, list[icon])
end
function Questie.API.SetWorldMapZoneTransform(from, to, l, t, w, h) rects[to] = rects[to] or {} rects[to][from] = { l, t, w, h } Soon() return true end
function Questie.API.SetWorldMapViewport(id, a, b, c, d) boxes[id] = { a, b, c, d } Soon() return true end
function Questie.API.ClearWorldMapViewport(id) local was = boxes[id] boxes[id] = nil Soon() return was ~= nil end
map:AddDataProvider(provider)
"""

# Questie's own files: the modules they import, as far as they call them
OWN = r"""
Questie = { API = { isReady = true }, db = { profile = {} } }
local modules = {}
QuestieLoader = { _modules = modules }
function QuestieLoader:ImportModule(n) modules[n] = modules[n] or { private = {} } return modules[n] end
QuestieLoader.CreateModule = QuestieLoader.ImportModule
local HBD = QuestieLoader:ImportModule("HBD")
HBD.mapData = { [1] = { mapType = 3 }, [2] = { mapType = 3 } }
function HBD.RegisterCallback() end
function HBD:GetWorldCoordinatesFromZone(x, y, id) local r = RECT[id] return r[1] + x * 0.1, r[3] + y * 0.1, 0 end
function HBD:GetZoneCoordinatesFromWorldInstance(x, y, _, id) local r = RECT[id] return (x - r[1]) / 0.1, (y - r[3]) / 0.1 end
function HBD:GetAzerothWorldMapCoordinatesFromWorld() return 0.5, 0.5 end
QuestieLoader:ImportModule("TaintWatch").Note = function() end
QuestieLoader:ImportModule("QuestieMap").utils = { MAX_ICON_BASE_FRAME_LEVEL = 8992 }
function CreateFromMixins(m) local t = {} for k, v in pairs(m) do t[k] = v end return t end
MapCanvasDataProviderMixin = { GetMap = function() return map end, OnMapChanged = function(self) self:RefreshAllData() end }
MapCanvasPinMixin = {}
function CreateFramePool() return {} end
Minimap = Frame()
function Minimap:GetZoom() return 0 end
function GetCVar() return "0" end
WOW_PROJECT_ID = 99
"""

LEVELS = r"""
levels = {}
local set = function(l, low) levels[#levels + 1] = l or "none" lowLevel = low return true end
"""


class Layer(unittest.TestCase):
    def setUp(self):
        self.lua = LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(GAME)
        if QUESTIE:
            self.lua.execute(OWN)
            self.run_file(Path(QUESTIE) / "Libs/HereBeDragons/HereBeDragons-Pins-2.0.lua", "'Questie'")
            self.lua.execute("lib = QuestieLoader:ImportModule('HBDPins')"
                             " lib.worldmapProviderPin.UseFrameLevelType = function() end"
                             " lib.worldmapProviderPin.SetScalingLimits = function() end")
            self.run_file(Path(QUESTIE) / "Public/WorldMapIcons.lua", "'Questie'")
            self.lua.execute(LEVELS + "QuestieLoader:ImportModule('QuestieMap').SetWorldMapIconBaseFrameLevel = set")
        else:
            self.lua.execute(STAND_IN + LEVELS + "Questie.API.SetWorldMapIconBaseFrameLevel = set")
        self.run_file(ROOT / "QuestieLayer.lua", "'OpenMap', ns")
        self.run_file(ROOT / "OwnView.lua", "'OpenMap', ns")
        self.lua.execute("""
            mod:SetupOwnView(map)
            mod.QUESTIE_MODULE = "Questie's HBDPins"
            function mod.QuestieModule() return lib end
            local function Icon(id, x, y)
                local icon = Frame(UIParent)
                icon:Hide() icon.level, icon.fixed = 2097, true
                icon.UiMapID, icon.x, icon.y = id, x * 100, y * 100
                lib:AddWorldMapIconMap("Questie", icon, id, x, y, 3)
                return icon
            end
            here, next_, far = Icon(1, 0.5, 0.5), Icon(2, 0.2, 0.5), Icon(2, 0.9, 0.5)
            function On(icon) return icon.parent == map.layer and icon.shown end
        """)

    def run_file(self, path, args):
        self.lua.execute("local f = assert(loadstring(..., '%s')) f(%s)" % (Path(path).name, args), Path(path).read_text(encoding="utf-8"))

    def set_up(self):
        self.lua.execute("assert(mod.QuestieShared(lib)) mod.SetUpQuestieLayer(lib, map) NextFrame()")

    def check(self, code, msg=None):
        self.assertTrue(self.lua.eval(code), msg or code)

    def test_the_next_zones_icons_show_where_they_are(self):
        self.lua.execute("GoTo(1)")
        self.check("not On(next_)")                         # (Questie alone: this zone's own map only)
        self.set_up()
        self.check("On(here) and On(next_)")
        x = self.lua.eval("mod.PinRegistry(lib)[next_].layerX")
        self.assertAlmostEqual(x, 1.2)                      # (a fifth into the zone to the right)
        self.check("not On(far)", "1.9 widths over: past the half width kept round the map")

    def test_looked_at_again_only_as_the_view_leaves_the_box(self):
        self.lua.execute("calls = 0 local f = Questie.API.SetWorldMapViewport"
                         " Questie.API.SetWorldMapViewport = function(...) calls = calls + 1 return f(...) end")
        self.set_up()
        self.lua.execute("calls = 0 for i = 1, 20 do Look(0.45 + i * 0.002, 0.45, 0.05, 0.05) end")
        self.assertEqual(self.lua.eval("calls"), 0, "a pan inside the box asked Questie again")
        self.lua.execute("Look(0.5, 0.45, 0.1, 0.1)")       # (zoomed out: the next zone's far side in view)
        self.assertEqual(self.lua.eval("calls"), 1)
        self.check("On(far)")

    def test_quest_icons_over_openmaps(self):
        self.set_up()
        level = self.lua.eval("levels[#levels]")
        self.assertEqual(level + 4, 2091 + 5 + 1)           # (Questie's quest icons: 4 over the base, #393)
        if self.lua.eval("lowLevel"):                       # (nil: a Questie from before its PR 8791)
            low = self.lua.eval("lowLevel")
            self.assertGreater(low, 2083)                   # its townsfolk: over the art ...
            self.assertLess(low + 3, 2091)                  # ... and under OpenMap's icons, all four levels of them
        else:
            self.assertTrue(QUESTIE, "the townsfolk's own level never asked for")

    def test_the_games_own_map_as_questie_has_it(self):
        self.set_up()
        self.lua.execute("stitched = false GoTo(1)")
        self.assertEqual(self.lua.eval("levels[#levels]"), "none")
        self.check("On(here) and not On(next_)")

    def test_not_ready_yet_then_asked_again(self):
        self.lua.execute("Questie.API.isReady = false")
        self.set_up()
        self.check("#levels == 0")
        self.lua.execute("Questie.API.isReady = true Look(0.45, 0.45, 0.05, 0.05)")
        self.check("On(next_)")

    def test_an_error_from_questie_stops_the_asking(self):
        self.lua.execute("tries = 0 Questie.API.SetWorldMapViewport = function() tries = tries + 1 error('changed') end")
        self.set_up()
        self.lua.execute("for i = 1, 5 do Look(0.3, 0.3, 0.2, 0.2) end")
        self.assertEqual(self.lua.eval("tries"), 1)

    def test_in_a_fight_on_the_own_view_and_back(self):
        self.set_up()
        self.lua.execute("fight = true assert(mod.OwnViewStart()) NextFrame()")
        self.check("here.shown and here.parent ~= map.layer and here.parent ~= UIParent")
        self.assertEqual(self.lua.eval("here.scale"), 1, "the layer's scale kept on the view")
        self.assertGreater(self.lua.eval("here.level"), 9000)
        # (Questie's layer lets go of it: another refresh there doesn't size or move it)
        self.check("(function() for icon in lib.EnumerateWorldMapIcons() do if icon == here then return false end end return true end)()")
        self.lua.execute("fight = false mod.OwnViewStop(false)")
        self.check("On(here) and On(next_)")
        self.assertEqual(self.lua.eval("here.level"), 2097)
        self.assertEqual(self.lua.eval("here.strata"), "MEDIUM")

    def test_the_map_closed_in_a_fight(self):
        self.set_up()
        self.lua.execute("fight = true mod.OwnViewStart() map.shown = false mod.OwnViewStop(false)")
        self.check("not here.shown and here.parent == UIParent")
        self.lua.execute("map.shown = true lib.worldmapProvider:RefreshAllData()")   # (as the game does on opening)
        self.check("On(here)")

    def test_no_icon_list_leaves_the_icons_off_the_fights_view_only(self):
        self.lua.execute("lib.EnumerateRegisteredWorldMapIcons = nil")
        self.set_up()
        self.check("On(here)")
        self.lua.execute("fight = true assert(mod.OwnViewStart()) mod.OwnViewStop(false)")
        self.check("On(here)")

    def test_a_list_of_another_shape(self):
        for bad in ("function() error('gone') end", "function() return 1 end", "function() end", "true"):
            self.lua.execute("lib.EnumerateRegisteredWorldMapIcons = " + bad)
            self.assertIsNone(self.lua.eval("mod.PinRegistry(lib)"))

    def test_nothing_on_blizzards_map_under_the_controllers_view(self):
        self.lua.execute("GoTo(1) pad = true mod.HoldSharedIcons(lib, function() return pad end)")
        self.check("not On(here)")
        self.lua.execute("GoTo(2) GoTo(1)")
        self.check("not On(here) and not On(next_)")
        self.lua.execute("assert(mod.PinRegistry(lib)[here], 'still listed, for the view')")
        self.lua.execute("pad = false lib.worldmapProvider:RefreshAllData()")
        self.check("On(here)")

    def test_an_older_questie_isnt_taken_for_it(self):
        self.lua.execute("old = { worldmapPins = {}, worldmapProvider = { HandlePin = function() end } }")
        self.check("not mod.QuestieShared(old)")
        self.check("mod.PinRegistry(old) == old.worldmapPins and mod.TakeSharedIcon(old, here) == false")


class Wired(unittest.TestCase):
    """Extras.lua hands the new Questie to QuestieLayer.lua, and passes Declutter.lua its icons, not its layer"""
    SRC = (ROOT / "Extras.lua").read_text(encoding="utf-8")

    def test_taken_over_without_handlepin(self):
        fn = re.search(r"\nlocal function SetUpPins\(name, pins\).*?\nend\n", self.SRC, re.S).group(0)
        lua = LuaRuntime(unpack_returned_tuples=True)
        lua.execute("""
            map, questie, pinTemplates = {}, {}, {}
            function PinSpec() return { template = "Questie-WorldMapLayer", questie = true } end
            mod = { QuestieShared = function() return new end, SetUpQuestieLayer = function(p) got = p end }
            lib = { worldmapProvider = {} }
        """ + fn + "\nSetUp = SetUpPins")
        self.assertEqual(lua.eval("SetUp('q', lib)"), "unknown")
        lua.execute("new = true")
        self.assertEqual(lua.eval("SetUp('q', lib)"), "done")
        self.assertTrue(lua.eval("got == lib and questie.shared and pinTemplates['Questie-WorldMapLayer']"))

    def test_the_layer_is_no_icon(self):
        fn = re.search(r"\nfunction S\.ForeignPins\(fn\).*?\nend\n", self.SRC, re.S).group(0)
        lua = LuaRuntime(unpack_returned_tuples=True)
        lua.execute("""
            S, seen = {}, {}
            questie, pinTemplates = { shared = true, template = "layer" }, { layer = true, other = true }
            map = { EnumeratePinsByTemplate = function(_, t) return pairs({ [t .. " pin"] = true }) end }
            mod = { EachSharedIcon = function(fn) fn("icon", "layer pin") end }
        """ + fn + "\nS.ForeignPins(function(pin) seen[pin] = true end)")
        self.assertTrue(lua.eval("seen['icon'] and seen['other pin'] and not seen['layer pin']"))


if __name__ == "__main__":
    unittest.main()
