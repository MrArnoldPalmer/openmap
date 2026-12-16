"""Overlapping icons (Declutter.lua) in Lua 5.1: python -P tools/offline-test/declutter.py.

Which icons a pass hides or moves, against stubbed pin sets: townsfolk give way to the other icons (quests,
flight masters ...), never to each other.
"""
from pathlib import Path
import unittest

from lupa.lua51 import LuaRuntime


ROOT = Path(__file__).resolve().parents[2] / "OpenMap"
DECLUTTER = ROOT / "Map" / "Declutter.lua"

STUB = r"""
NOW, frames = 0, {}
GetTime = function() return NOW end
geterrorhandler = function() return error end
CreateFrame = function()
	local f = { scripts = {}, shown = true }
	function f:SetScript(k, fn) self.scripts[k] = fn end
	function f:Hide() self.shown = false end
	function f:Show() self.shown = true end
	frames[#frames + 1] = f
	return f
end
local visible = { IsVisible = function() return true end }
-- a 14 px icon centred at x, y (screen px); SetPoint's offset moves it
function Pin(x, y)
	local p = { x = x, y = y, dx = 0, dy = 0, shown = true, anchor = {} }
	function p:GetCenter() return self.x + self.dx, self.y + self.dy end
	function p:GetEffectiveScale() return 1 end
	function p:GetWidth() return 14 end
	function p:GetHeight() return 14 end
	function p:IsShown() return self.shown end
	function p:IsVisible() return self.shown end
	function p:GetAlpha() return 1 end
	function p:Show() self.shown = true end
	function p:Hide() self.shown = false end
	function p:GetParent() return visible end
	function p:ClearAllPoints() end
	function p:SetPoint(_, _, _, dx, dy) self.dx, self.dy = dx, dy end
	return p
end
sets = {}
function Set(key, pins) sets[key] = { pins = pins, frame = visible } end
S = { PinSets = function() return sets end, Roots = function() return nil, visible end }
function S.SetPinSetOn(set, on) set.on = on end
function S.AddPin(set, x, y) local p = Pin(x, y) set.pins[#set.pins + 1] = p return p end
mod = { defaults = {}, db = { declutter = "hide" } }
ns = { MapStitch = S, GetModule = function() return mod end }
function Pass()
	S.Declutter()
	NOW = NOW + 1                   -- (still past REST: the pass runs)
	ran = false
	for _, f in ipairs(frames) do if f.shown and f.scripts.OnUpdate then f.scripts.OnUpdate(f) ran = not f.shown end end
	assert(ran, 'a pass ran')
end
"""


class DeclutterTests(unittest.TestCase):
    def setUp(self):
        self.lua = LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(STUB)
        self.lua.execute("local f = ...; f('OpenMap', ns)", self.lua.eval("loadstring")(DECLUTTER.read_text(encoding="utf-8")))

    def test_trainers_side_by_side_all_stay(self):
        # (Orgrimmar's Valley of Honor zoomed out a step: four trainers' icons touching, three were hidden)
        self.lua.execute("""
            a, b, c, d = Pin(100, 100), Pin(108, 100), Pin(116, 100), Pin(104, 106)
            Set("tf_prof_alchemy", { a }) Set("tf_prof_herbalism", { b }) Set("tf_profTrainer", { c, d })
            Pass()
            assert(a.shown and b.shown and c.shown and d.shown, 'no trainer hidden for another')
            assert(a.dx == 0 and b.dx == 0 and c.dx == 0 and d.dx == 0, "each on its own place")
        """)

    def test_townsfolk_still_give_way_to_a_quest(self):
        self.lua.execute("""
            q, t = Pin(100, 100), Pin(104, 100)
            Set("quests", { q }) Set("tf_prof_alchemy", { t })
            Pass()
            assert(q.shown and not t.shown, 'the trainer under the quest hidden')
            sets.quests = nil
            Pass()
            assert(t.shown, 'and back once the quest is gone')
        """)

    def test_a_new_townsfolk_icon_waits_for_the_pass(self):
        # (#690: townsfolk icons turned on came up for a split second, then the pass hid those under an icon)
        self.lua.execute("""
            q = Pin(100, 100)
            Set("quests", { q }) Set("tf_vendor", {})
            local under, free = S.AddPin(sets.tf_vendor, 104, 100), S.AddPin(sets.tf_vendor, 300, 300)
            assert(not under.shown and not free.shown, 'neither up before the pass')
            Pass()
            assert(not under.shown, 'the one under the quest never came up')
            assert(free.shown, 'the free one shown by the pass')
            local quest = S.AddPin(sets.quests, 200, 200)
            assert(quest.shown, 'only the townsfolk wait')
        """)

    def test_a_townsfolk_icon_put_aside_stays_so_out_of_view(self):
        # (it was shown again as it left the view, then up for REST as it came back: a flash on every zoom)
        self.lua.execute("""
            local hidden = { IsVisible = function() return false end }
            q, t = Pin(100, 100), Pin(104, 100)
            Set("quests", { q }) Set("tf_vendor", { t })
            Pass()
            assert(not t.shown)
            sets.tf_vendor.frame = hidden
            Pass()
            assert(not t.shown, 'still aside out of view')
            sets.quests = nil
            sets.tf_vendor.frame = { IsVisible = function() return true end }
            assert(not t.shown, 'not up before the pass')
            Pass()
            assert(t.shown, 'shown by the pass, room now')
        """)

    def test_off_shows_every_townsfolk_icon_at_once(self):
        self.lua.execute("""
            mod.db.declutter = "off"
            Set("tf_vendor", {})
            assert(S.AddPin(sets.tf_vendor, 100, 100).shown)
        """)

    def test_move_puts_townsfolk_beside_each_other_first(self):
        self.lua.execute("""
            mod.db.declutter = "move"
            a, b = Pin(100, 100), Pin(104, 100)
            Set("tf_innkeeper", { a }) Set("tf_vendor", { b })
            Pass()
            assert(a.shown and b.shown)
            assert(a.dx == 0 and (b.dx ~= 0 or b.dy ~= 0), 'the lesser one moved beside it')
        """)

    def test_a_box_that_is_no_icon_is_left_out(self):
        # (#780: one as big as the zoomed map filled millions of grid cells, 19 s and 2 GB of tables)
        self.lua.execute("""
            local sizes = { 200000, math.huge, 0 / 0 }
            for i = 1, 3 do
                local big, t, u = Pin(100, 100), Pin(100, 100), Pin(300, 300)
                big.GetWidth = function() return sizes[i] end
                big.GetHeight = big.GetWidth
                S.ForeignPins = function(fn) fn(big) end
                Set("quests", { big }) Set("tf_vendor", { t, u })
                local steps = 0
                debug.sethook(function() steps = steps + 1 if steps > 50 then error("ran too long") end end, "", 10000)
                Pass()
                debug.sethook()
                assert(t.shown and u.shown, 'nothing hidden for it')
            end
            S.ForeignPins = nil
            -- (a townsfolk one of that size, and one far off)
            local t, far, u = Pin(100, 100), Pin(1e300, 100), Pin(104, 100)
            t.GetWidth = function() return 1e9 end
            Set("quests", {}) Set("tf_vendor", { t, far, u })
            Pass()
            assert(t.shown and far.shown and u.shown)
        """)

    def test_only_a_set_turned_on_or_off_is_laid_out_at_once(self):
        # (your pins' set is set again on every map change: a pass each time, as the map opens, #780)
        self.lua.execute("""
            q, t = Pin(100, 100), Pin(104, 100)
            Set("quests", { q }) Set("tf_vendor", { t })
            S.SetPinSetOn(sets.tf_vendor, true)
            assert(not t.shown, 'turned on: at once')
            t.shown, t.omClut = true, nil
            S.SetPinSetOn(sets.tf_vendor, true)
            assert(t.shown, 'on already: not yet')
            Pass()
            assert(not t.shown, 'with the next pass')
        """)


if __name__ == "__main__":
    unittest.main()
