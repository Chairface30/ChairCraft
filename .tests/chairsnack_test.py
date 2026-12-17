# Relocated into Chaircraft on 2026-09-22, when the standalone addon folders
# were deleted. Until then this ran as a runtime-patched copy of that addon's
# own suite; there is no upstream to re-run against any more, so it lives here.
# Offline checks for SnapSnack (needs: pip install lupa).
#   python .tests/snapsnack_test.py
# 1. Every .lua file parses as Lua 5.1 (the dialect WoW uses).
# 2. Loads the addon against a mocked client and takes it through a login, which
#    is the step that has broken twice without anything noticing until it was
#    noticed in the game.
import glob, io, os, sys
from lupa import lua51

os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

HARNESS = r'''
-- Frames: any CamelCase key is a method; lowercase keys are plain fields.
FRAMES, EVENT_FRAMES, PRINTED = {}, {}, {}

local Mock
local function Method(k)
    return setmetatable({}, {
        __index = function(_, key)
            if type(key) == "string" and key:match("^%u") then return Method(key) end
        end,
        __call = function(_, self, ...)
            if type(self) ~= "table" then return Mock() end
            if k == "Show" then rawset(self, "_shown", true)
            elseif k == "Hide" then rawset(self, "_shown", false)
            elseif k == "IsShown" then return rawget(self, "_shown") == true
            elseif k == "IsVisible" then return rawget(self, "_shown") == true
            elseif k == "SetText" then rawset(self, "_text", (...))
            elseif k == "GetText" then return rawget(self, "_text")
            elseif k == "SetSize" then
                local w, h = ...
                rawset(self, "_w", w); rawset(self, "_h", h)
            elseif k == "GetWidth" then return rawget(self, "_w") or 0
            elseif k == "GetHeight" then return rawget(self, "_h") or 0
            elseif k == "GetSize" then
                return rawget(self, "_w") or 0, rawget(self, "_h") or 0
            elseif k == "GetCenter" then return 512, 384
            elseif k == "GetEffectiveScale" then return 1
            elseif k == "GetFrameLevel" then return 1
            elseif k == "GetFontString" then return Mock()
            elseif k == "GetNumPoints" then return 0
            elseif k == "SetScript" then
                local name, fn = ...
                local s = rawget(self, "_scripts") or {}
                s[name] = fn
                rawset(self, "_scripts", s)
            elseif k == "RegisterEvent" then
                local e = rawget(self, "_events")
                if not e then
                    e = {}
                    rawset(self, "_events", e)
                    table.insert(EVENT_FRAMES, self)
                end
                e[(...)] = true
            end
            return Mock()
        end,
    })
end
Mock = function()
    local f = setmetatable({}, { __index = function(_, key)
        if type(key) == "string" and key:match("^%u") then return Method(key) end
    end })
    table.insert(FRAMES, f)
    return f
end
MOCK = Mock

function CreateFrame(ftype, name, parent, template)
    local f = Mock()
    rawset(f, "_parent", parent)

    -- Templates bring fields as well as methods, and code written against a
    -- template reaches for them by name. A checkbox has its label; a slider
    -- has the three font strings around it.
    if template then
        if template:find("CheckButton") or template:find("Checkbox") then
            rawset(f, "text", Mock())
        end
        if template:find("Slider") then
            rawset(f, "Low", Mock())
            rawset(f, "High", Mock())
            rawset(f, "Text", Mock())
        end
        if template:find("InputBox") or template:find("EditBox") then
            rawset(f, "Instructions", Mock())
        end
    end

    if name then
        _G[name] = f
        -- Templates also make globals out of their children, which older code
        -- looks up by name.
        _G[name .. "Text"] = Mock()
        _G[name .. "Low"] = Mock()
        _G[name .. "High"] = Mock()
    end
    return f
end

function FireEvent(ev, arg1, ...)
    for _, f in ipairs(EVENT_FRAMES) do
        if f._events[ev] and f._scripts and f._scripts.OnEvent then
            f._scripts.OnEvent(f, ev, arg1, ...)
        end
    end
end

UIParent, GameTooltip, WorldFrame = Mock(), Mock(), Mock()
Minimap = Mock()
function GameTooltip_Hide() end
IMMEDIATE_TIMERS = false
C_Timer = {
    After = function(_, fn) if IMMEDIATE_TIMERS then fn() end end,
    NewTicker = function() return { Cancel = function() end } end,
}
SlashCmdList, UISpecialFrames, tinsert = {}, {}, table.insert
UIDROPDOWNMENU_MENU_VALUE = nil
NUM_BAG_SLOTS, NUM_CHAT_WINDOWS = 4, 3
BACKPACK_CONTAINER, BANK_CONTAINER = 0, -1
function print(...)
    local parts = {}
    for i = 1, select("#", ...) do parts[#parts + 1] = tostring((select(i, ...))) end
    table.insert(PRINTED, table.concat(parts, " "))
end
function wipe(t) for k in pairs(t) do t[k] = nil end return t end
-- A clock that can be moved. Bootstrap waits fifteen seconds for the saved
-- data before giving up, and a frozen clock plus timers that fire at once is
-- an infinite retry rather than a test.
NOW = 1000
function GetTime() return NOW end
function InCombatLockdown() return false end
function IsShiftKeyDown() return false end
function IsControlKeyDown() return false end
function IsAltKeyDown() return false end
function GetCursorInfo() return nil end
function ClearCursor() end
function PlaySound() return true end
function StopSound() return true end
function GetLocale() return "enUS" end
function GetRealmName() return "Testrealm" end
function UnitName() return "Tester" end
function UnitGUID() return "Player-4613-00000001" end
function UnitClass() return "Druid", "DRUID" end
function UnitLevel() return 60 end
function UnitExists(unit) return unit == "player" end
function UnitAffectingCombat() return false end
function IsResting() return true end
function IsMounted() return false end
function IsIndoors() return false end
function IsInInstance() return false, "none" end
function IsInGroup() return false end
function IsInRaid() return false end
function GetNumGroupMembers() return 0 end
function GetZonePVPInfo() return "sanctuary" end
function GetRealZoneText() return "Elwynn Forest" end
function GetSubZoneText() return "" end
function GetZoneText() return "Elwynn Forest" end
function GetMinimapZoneText() return "Elwynn Forest" end
function GetInventoryItemID() return nil end
function GetInventoryItemLink() return nil end
function GetPetFoodTypes() return nil end
function HasPetUI() return false end
function GetSpellInfo(id) return "Spell " .. tostring(id) end
function GetSpellTexture() return 100 end
function GetItemSpell() return nil end
function IsUsableItem() return true end
function GetItemCooldown() return 0, 0, 1 end
function GetItemCount() return 5 end
function date() return "2026-01-01" end

-- Mixins and helpers the modern widgets are built from. These are tables the
-- client provides, not methods on a frame, so the frame mock cannot invent
-- them.
MinimalSliderWithSteppersMixin = {
    Label = { Right = 1, Left = 2, Top = 3, Min = 4, Max = 5 },
    Event = { OnValueChanged = "OnValueChanged" },
}
function CreateMinimalSliderFormatter() return function(value) return tostring(value) end end
function Mixin(target, ...) return target end
function CreateFromMixins() return MOCK() end
function CreateAndInitFromMixin() return MOCK() end
ScrollUtil = setmetatable({}, { __index = function() return function() return MOCK() end end })

-- Items. Only the handful the bars care about need to exist.
ITEMS = {
    [4536] = { name = "Shiny Red Apple", class = "Consumable", sub = "Food & Drink",
               level = 5, icon = 100 },
    [1179] = { name = "Ice Cold Milk", class = "Consumable", sub = "Food & Drink",
               level = 5, icon = 101 },
    [118]  = { name = "Minor Healing Potion", class = "Consumable", sub = "Potion",
               level = 5, icon = 102 },
    [2455] = { name = "Minor Mana Potion", class = "Consumable", sub = "Potion",
               level = 5, icon = 103 },
    [1251] = { name = "Linen Bandage", class = "Consumable", sub = "Bandage",
               level = 5, icon = 104 },
}

function GetItemInfo(id)
    local item = ITEMS[tonumber(id)]
    if not item then return nil end
    return item.name, "|Hitem:" .. id .. "|h[" .. item.name .. "]|h", 1, 10,
           item.level, item.class, item.sub, 20, "", item.icon, 100
end
function GetItemInfoInstant(id)
    local item = ITEMS[tonumber(id)]
    if not item then return nil end
    return tonumber(id), "", "", "", item.icon, 0, 5
end
C_Item = {
    GetItemInfo = function(id) return GetItemInfo(id) end,
    GetItemInfoInstant = function(id) return GetItemInfoInstant(id) end,
    GetItemCount = function() return 5 end,
    GetItemSpell = function(id) return GetItemSpell(id) end,
    IsUsableItem = function() return true end,
    GetItemCooldown = function() return 0, 0, 1 end,
}

-- Bags: one of each item, in bag 0.
BAGS = { [0] = { 4536, 1179, 118, 2455, 1251 } }
function GetContainerNumSlots(bag) return #(BAGS[bag] or {}) end
function GetContainerItemID(bag, slot) return (BAGS[bag] or {})[slot] end
function GetContainerItemInfo(bag, slot)
    local id = GetContainerItemID(bag, slot)
    if not id then return nil end
    return { itemID = id, stackCount = 5, iconFileID = (ITEMS[id] or {}).icon }
end
function GetContainerItemLink(bag, slot)
    local id = GetContainerItemID(bag, slot)
    return id and ("|Hitem:" .. id .. "|h") or nil
end
C_Container = {
    GetContainerNumSlots = function(bag) return GetContainerNumSlots(bag) end,
    GetContainerItemID = function(bag, slot) return GetContainerItemID(bag, slot) end,
    GetContainerItemInfo = function(bag, slot) return GetContainerItemInfo(bag, slot) end,
    GetContainerItemLink = function(bag, slot) return GetContainerItemLink(bag, slot) end,
    GetContainerItemCooldown = function() return 0, 0, 1 end,
}

C_Spell = {
    GetSpellInfo = function(id) return { name = "Spell " .. tostring(id), spellID = id,
                                         iconID = (SPELL_ICONS or {})[id] } end,
    GetSpellName = function(id) return "Spell " .. tostring(id) end,
    GetSpellTexture = function() return 100 end,
    GetSpellCooldown = function() return { duration = 0, startTime = 0 } end,
    DoesSpellExist = function() return true end,
}
C_AddOns = { GetAddOnMetadata = function() return "2.64" end }
C_UnitAuras = { GetBuffDataByIndex = function() return nil end }

-- Tooltips the item scanner reads through.
function CreateTooltipMock()
    local tip = Mock()
    tip.NumLines = function() return 0 end
    return tip
end
'''

failures = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name + ("" if cond else "  " + str(detail)))
    if not cond:
        failures.append(name)

FILES = ["Core.lua", "Database.lua", "ItemData.lua", "Items.lua", "AutoBar.lua",
         "Crafting.lua", "Flyouts.lua", "BuffFood.lua", "Grid.lua", "Config.lua", "Bootstrap.lua"]
FILES = ["ChairSnack/" + _f for _f in FILES]

# --- 1. syntax ------------------------------------------------------------
L = lua51.LuaRuntime(unpack_returned_tuples=True)
loadstring = L.eval("function(s,n) return loadstring(s,n) end")
for f in FILES:
    res = loadstring(io.open(f, encoding="utf-8").read(), "@" + f)
    fn, err = (res if isinstance(res, tuple) else (res, None))
    check("parses " + f, fn is not None, err)
if failures:
    sys.exit(1)


def boot(setup=""):
    L = lua51.LuaRuntime(unpack_returned_tuples=True)
    L.execute(HARNESS)
    L.execute(setup)
    run = L.eval("function(s, n) local f = assert(loadstring(s, n)); f('Chaircraft', suite) end")
    L.execute("addon = {}; suite = { ChairSnack = addon }; suite.UnitFullName = function(unit) local ok, a, b = pcall(UnitName, unit) if not ok or a == nil then return nil end a = tostring(a) if b ~= nil and tostring(b) ~= \"\" then return a .. \" \" .. tostring(b) end return a end")
    L.execute('suite.IsSecret = function(v) return not pcall(function() return "" .. tostring(v) end) end')
    for f in FILES:
        run(io.open(f, encoding="utf-8").read(), "@" + f)
    return L


# --- 2. a login ------------------------------------------------------------
# The whole of the point: an addon that throws on the way up leaves no bars and
# no error anyone reads, because script errors are off by default on this
# client.
print("-- logging in")
L = boot('SnapSnackDB = nil')
L.execute('FireEvent("ADDON_LOADED", "Chaircraft")')

error = None
try:
    L.execute('SnapSnackDB = { version = 2 }')
    L.execute('FireEvent("PLAYER_LOGIN")')
except Exception as exc:
    error = str(exc)

check("the addon gets through a login without erroring", error is None, error)

printed = chr(10).join(L.eval("PRINTED").values()) if error is None else ""
check("and leaves the load message to ChairCraft", "loaded" not in printed, printed[:300])

# --- 3. a panel that will not build ---------------------------------------
# What actually happened in the game: one options panel threw, and because the
# ten panels were built in a row inside SetupConfig -- which is inside
# Bootstrap -- the addon ended up with no bars at all. A tab is worth losing.
# The addon is not.
print("-- one broken panel")
L = boot("""
SnapSnackDB = { version = 2 }
-- Something the slider panels need, taken away. Any missing client API would
-- do; this is one the real client actually changed.
MinimalSliderWithSteppersMixin = nil
""")
L.execute('FireEvent("ADDON_LOADED", "Chaircraft")')

error = None
try:
    L.execute('FireEvent("PLAYER_LOGIN")')
except Exception as exc:
    error = str(exc)

check("a panel that cannot be built does not stop the login", error is None, error)

printed = chr(10).join(L.eval("PRINTED").values()) if error is None else ""
check("what it says is said as ChairCraft", "ChairCraft|r:" in printed and "ChairSnack|r:" not in printed, printed[:400])
check("and says which part failed",
      "could not be built" in printed, printed[:400])

# The bars are the thing that has to survive, so check one exists and holds
# what the bag scan found.
check("the bars were still built",
      L.eval("(function() local n = 0 for _ in pairs(addon.frames or {}) do "
             "n = n + 1 end return n end)()") > 0,
      L.eval("(function() local n = 0 for _ in pairs(addon.frames or {}) do "
             "n = n + 1 end return n end)()"))

# --- 4. bootstrap draws what it built -------------------------------------
# The other half of the same fault: bootstrap built and filled the bars but
# left the drawing to a login branch that had already been skipped.
print("-- bootstrap finishes the job")
L = boot("SnapSnackDB = { version = 2 }")
L.execute("""
DREW = 0
local original = addon.UpdateAllGrids
addon.UpdateAllGrids = function(self, ...)
    DREW = DREW + 1
    return original(self, ...)
end
""")
L.execute('FireEvent("ADDON_LOADED", "Chaircraft")')
L.execute('FireEvent("PLAYER_LOGIN")')
check("the bars are drawn during bootstrap itself",
      L.eval("DREW") >= 1, L.eval("DREW"))

# And when the saved data is late -- which is this client's normal -- the
# login branch is skipped entirely, so bootstrap is the only thing that can
# have drawn them.
L = boot("SnapSnackDB = nil")
L.execute("""
DREW = 0
local original = addon.UpdateAllGrids
addon.UpdateAllGrids = function(self, ...)
    DREW = DREW + 1
    return original(self, ...)
end
""")
L.execute('FireEvent("ADDON_LOADED", "Chaircraft")')
L.execute('FireEvent("PLAYER_LOGIN")')
check("with no saved data yet, login alone draws nothing",
      L.eval("DREW") == 0, L.eval("DREW"))

# The grace period expires and bootstrap runs on defaults.
L.execute("NOW = NOW + 20")
L.execute("IMMEDIATE_TIMERS = true")
L.execute('FireEvent("PLAYER_ENTERING_WORLD")')
check("and when bootstrap finally runs, it draws them",
      L.eval("DREW") >= 1, L.eval("DREW"))


# --- opened from anywhere, it opens inside the Chaircraft menu ------------
print("-- inside the Chaircraft menu")
L = boot('SnapSnackDB = nil')
L.execute('FireEvent("ADDON_LOADED", "Chaircraft")')
L.execute('SnapSnackDB = { version = 2 }')
L.execute('FireEvent("PLAYER_LOGIN")')
L.execute("""
HOSTED = 0
SELECTED = nil
local select = addon.SelectGrid
addon.SelectGrid = function(self, id, ...) SELECTED = id return select(self, id, ...) end
ChairPlusNS = { OpenPartPage = function(token)
    HOSTED = HOSTED + 1
    local w = addon:GetConfigWindow()
    w.chairEmbedded = true
    addon:OpenConfig()
    return true
end }
""")
L.execute('addon:OpenConfig("petfood")')
check("opening the config goes through the menu, once", L.eval("HOSTED") == 1,
      str(L.eval("HOSTED")))
check("and still lands on the section it was asked for",
      L.eval("SELECTED") == "petfood", str(L.eval("SELECTED")))
check("the window lists what the menu hides",
      L.eval("#addon:GetConfigWindow().chairChrome") == 2)

# The minimap icon sits in the minimap ring the way LibDBIcon puts BugSack's
# and AtlasLoot's there: a 31px button on the minimap, the gold border round
# it, dragged round the edge and remembered as an angle.
print("-- the minimap icon")
L = boot('SnapSnackDB = nil')
L.execute('rawset(Minimap, "_w", 140) rawset(Minimap, "_h", 140)')
L.execute('FireEvent("ADDON_LOADED", "Chaircraft") SnapSnackDB = { version = 2 } FireEvent("PLAYER_LOGIN")')
L.execute("""
B = SnapSnackMinimapButton
""")
check("the icon is a button on the minimap", L.eval("B ~= nil and rawget(B, '_parent') == Minimap") is True)
check("the standard 31px size", L.eval("rawget(B, '_w')") == 31 and L.eval("rawget(B, '_h')") == 31)
L.execute("""
POINTS = {}
rawset(B, "SetPoint", function(self, ...) POINTS = { ... } end)
rawset(B, "ClearAllPoints", function() end)
addon:GetMinimapDB().minimapPos = 0
addon.PlaceMinimapButton(B)
""")
check("at 0 degrees it sits on the right edge of the minimap",
      L.eval("POINTS[2] == Minimap and math.abs(POINTS[4] - 75) < 0.01 and math.abs(POINTS[5]) < 0.01") is True,
      str([L.eval("POINTS[%d]" % i) for i in (1, 3, 4, 5)]))
L.execute("addon:GetMinimapDB().minimapPos = 90 addon.PlaceMinimapButton(B)")
check("and at 90 on the top edge",
      L.eval("math.abs(POINTS[4]) < 0.01 and math.abs(POINTS[5] - 75) < 0.01") is True)
L.execute("""
function GetCursorPosition() return 512 - 50, 384 - 50 end
B._scripts.OnDragStart(B)
B._scripts.OnUpdate(B)
B._scripts.OnDragStop(B)
""")
check("dragging moves it round the edge, and remembers the angle",
      abs(L.eval("addon:GetMinimapDB().minimapPos") - 225) < 0.01,
      str(L.eval("addon:GetMinimapDB().minimapPos")))
check("the old free-floating size setting is gone",
      L.eval("addon.minimapDefaults.size") is None)


print("-- polish: bag updates, ammo, aura fields")
L = boot('SnapSnackDB = nil')
L.execute('FireEvent("ADDON_LOADED", "Chaircraft") SnapSnackDB = { version = 2 }')
L.execute('IMMEDIATE_TIMERS = true FireEvent("PLAYER_LOGIN") IMMEDIATE_TIMERS = false')
L.execute("""
SCANS = 0
local real = addon.ScanBags
addon.ScanBags = function(self, ...) SCANS = SCANS + 1 return real(self, ...) end
PENDING = {}
C_Timer.After = function(_, fn) table.insert(PENDING, fn) end
FireEvent("BAG_UPDATE", 0) FireEvent("BAG_UPDATE", 1) FireEvent("BAG_UPDATE", 2)
local i = 1
while PENDING[i] do PENDING[i]() i = i + 1 end
""")
check("three bag updates in one frame are one rescan", L.eval("SCANS") == 1, L.eval("SCANS"))

L.execute("""
AMMO_ID = 2512
function GetInventoryItemID(unit, slot) return AMMO_ID end
function GetItemInfo(id)
    if id == 2512 then return "Rough Arrow", nil, nil, nil, nil, nil, nil, nil, nil, 132382 end
end
function GetInventoryItemCount() return 200 end
FIRST = addon:AmmoInfo()
AMMO_ID = nil
SECOND = addon:AmmoInfo()
""")
check("ammo shows what is loaded", L.eval("FIRST.count") == 200)
check("and when it runs out, the same ammo at 0 rather than nothing",
      L.eval("SECOND ~= nil and SECOND.count == 0 and SECOND.name == 'Rough Arrow'") is True)

print("-- drink only for classes with mana")
L = boot('SnapSnackDB = nil')
L.execute('FireEvent("ADDON_LOADED", "Chaircraft") SnapSnackDB = { version = 2 }')
L.execute('IMMEDIATE_TIMERS = true FireEvent("PLAYER_LOGIN") IMMEDIATE_TIMERS = false')
L.execute("""
local grid = addon:GetGrid(addon.AUTO_GRID_ID)
grid.enabled = true
-- The mock items carry no use spell, so nothing classifies them; say which
-- one is the drink outright.
addon.IsPlayerDrink = function(id) return id == 1179 end
function HasMilk()
    addon:UpdateAutoBar()
    for _, item in ipairs(grid.items) do
        if addon.GetItemIDFromData(item) == 1179 then return true end
    end
    return false
end
DRUID_MILK = HasMilk()
function UnitClass() return "Warrior", "WARRIOR" end
WARRIOR_MILK = HasMilk()
function UnitClass() return "Rogue", "ROGUE" end
ROGUE_MILK = HasMilk()
function UnitClass() return "Druid", "DRUID" end
""")
check("a druid gets drink on the food bar", L.eval("DRUID_MILK") is True)
check("a warrior does not", L.eval("WARRIOR_MILK") is False)
check("nor a rogue", L.eval("ROGUE_MILK") is False)

L.execute("""
SECRET = setmetatable({}, { __tostring = function() error("secret") end,
                            __concat = function() error("secret") end })
CLEAN, REFUSED = addon.LaunderAura({ name = SECRET, spellId = 1 })
PLAIN = addon.LaunderAura({ name = "Well Fed", spellId = 19705, duration = 900 })
""")
check("an aura whose name the client keeps secret is a refusal, not a crash",
      L.eval("CLEAN") is None and L.eval("REFUSED") is True)
check("a readable one comes through as it was",
      L.eval("PLAIN.name") == "Well Fed" and L.eval("PLAIN.spellId") == 19705)

print("-- crafting bar")
L = boot('SnapSnackDB = nil')
L.execute('FireEvent("ADDON_LOADED", "Chaircraft") SnapSnackDB = { version = 2 }')
L.execute('IMMEDIATE_TIMERS = true FireEvent("PLAYER_LOGIN") IMMEDIATE_TIMERS = false')
L.execute("""
-- What the game confirmed: a recipe's requirements say whether the anvil is met.
AT = {}            -- requirement name -> standing at it
KNOWN = { [3538] = true, [2656] = true }   -- Journeyman Blacksmithing, Smelting
ASKED = {}
C_TradeSkillUI = {
    GetRecipeRequirements = function(id)
        ASKED[#ASKED + 1] = id
        if id == 3328 then return { { name = "Anvil", met = AT.Anvil == true }, { name = "Blacksmith Hammer", met = true } } end
        if id == 2657 then return { { name = "Forge", met = AT.Forge == true } } end
        if id == 9999 then return { { name = "Cooking Fire", met = AT["Cooking Fire"] == true } } end
        return {}
    end,
    GetAllRecipeIDs = function() return { 1, 9999 } end,
}
function IsPlayerSpell(id) return KNOWN[id] == true end
LOCK = false
function InCombatLockdown() return LOCK end
grid = addon:GetGrid(addon.CRAFT_GRID_ID)
function SHOWN()
    local out = {}
    for _, item in ipairs(grid.items) do out[#out + 1] = item.slotKey .. "=" .. tostring(item.spellName) end
    return table.concat(out, " ")
end
""")
check("the crafting bar exists and is off by default",
      L.eval("grid ~= nil and grid.enabled == false and grid.isAuto == true") is True)
check("it is a reserved grid", L.eval("addon.RESERVED_GRIDS[addon.CRAFT_GRID_ID]") is True)
L.execute('AT.Anvil = true addon.CraftingTick()')
check("off: nothing shows even at an anvil", L.eval("SHOWN()") == "")
L.execute('grid.enabled = true AT.Anvil = false addon.CraftingTick()')
check("on, away from everything: empty", L.eval("SHOWN()") == "")
L.execute('AT.Anvil = true addon.CraftingTick()')
check("at an anvil: the Blacksmithing button, known rank by name",
      L.eval("SHOWN()") == "anvil=Spell 3538", L.eval("SHOWN()"))
check("it casts the profession spell by name",
      L.eval("grid.items[1].isSpell == true and grid.items[1].showInCombat == false") is True)
L.execute('AT.Forge = true addon.CraftingTick()')
check("anvil and forge: Blacksmithing and Smelting",
      L.eval("SHOWN()") == "anvil=Spell 3538 forge=Spell 2656", L.eval("SHOWN()"))
L.execute('AT["Cooking Fire"] = true addon.CraftingTick()')
check("a fire with Cooking not known: no Cooking button", "fire" not in L.eval("SHOWN()"))
L.execute('KNOWN[2550] = true addon.CraftingTick()')
check("Cooking known, but no recipe that names the fire yet: still nothing",
      "fire" not in L.eval("SHOWN()"))
L.execute('FireEvent("TRADE_SKILL_SHOW") AT.Forge = false addon.CraftingTick()')
check("after the professions window is opened, the fire's recipe is learned",
      L.eval("SHOWN()") == "anvil=Spell 3538 fire=Spell 2550", L.eval("SHOWN()"))
L.execute('LOCK = true AT.Anvil = false addon.CraftingTick()')
check("in combat the bar is left alone", "anvil" in L.eval("SHOWN()"))
L.execute('LOCK = false addon.CraftingTick()')
check("and catches up after", L.eval("SHOWN()") == "fire=Spell 2550", L.eval("SHOWN()"))
L.execute('grid.autoSlots.fire = false addon:UpdateCraftingBar()')
check("a station switched off on the options page stays off", L.eval("SHOWN()") == "")
L.execute('ASKED = {} addon.CraftingTick() addon.CraftingTick()')
check("each check asks a handful of recipes, not every one", 0 < L.eval("#ASKED") <= 12, L.eval("#ASKED"))
L.execute('C_TradeSkillUI = nil grid.autoSlots.fire = true')
err = None
try:
    L.execute('addon.CraftingTick() addon:CraftingCommand()')
except Exception as exc:
    err = str(exc)
check("a client with no professions API: no error, nothing shown", err is None and L.eval("SHOWN()") == "", err)

print("-- the crafting bar's Blacksmithing button")
L.execute('C_TradeSkillUI = { GetRecipeRequirements = function(id) if id == 3328 then return { { name = "Anvil", met = true } } end return {} end }')
L.execute('KNOWN = { [3538] = true, [17041] = true } grid.autoSlots.anvil = true addon:UpdateCraftingBar()')
check("a Master Axesmith still gets Blacksmithing, not the passive specialisation",
      L.eval("SHOWN()") == "anvil=Spell 3538", L.eval("SHOWN()"))

print("-- flyout bars: toys, pets, crafts")
L = boot('SnapSnackDB = nil')
L.execute('FireEvent("ADDON_LOADED", "Chaircraft") SnapSnackDB = { version = 2 }')
L.execute('IMMEDIATE_TIMERS = true FireEvent("PLAYER_LOGIN") IMMEDIATE_TIMERS = false')
for key, name in (("TOY_GRID_ID", "Toys (Flyout)"), ("PET_GRID_ID", "Pets (Flyout)"),
                  ("CRAFTS_GRID_ID", "Crafts (Flyout)")):
    check(name + " exists, is reserved and starts off",
          L.eval("(function() local g = addon:GetGrid(addon.%s) return g ~= nil and g.enabled == false "
                 "and g.isAuto == true and g.name == %r and addon.RESERVED_GRIDS[addon.%s] == true end)()"
                 % (key, name, key)) is True)
check("they are offered in the bar list",
      L.eval("(function() local n = 0 for _, e in ipairs(addon:GetGridList()) do "
             "if e.id == 'toys' or e.id == 'pets' or e.id == 'crafts' then n = n + 1 end end return n end)()") == 3)

L.execute("""
-- The Toy Box hands out only what its filters show.
TOY_FILTERED = { 101, 102, 103 }
OWNED_TOYS = { [101] = true, [103] = true, [104] = true }
COLLECTED_SHOWN = false
FLIPS = {}
C_ToyBox = {
    GetCollectedShown = function() return COLLECTED_SHOWN end,
    SetCollectedShown = function(v) COLLECTED_SHOWN = v FLIPS[#FLIPS + 1] = v end,
    GetNumFilteredToys = function() return COLLECTED_SHOWN and #TOY_FILTERED or 0 end,
    GetToyFromIndex = function(i) return TOY_FILTERED[i] end,
    GetToyInfo = function(id)
        local names = { [101] = "Zebra Kite", [103] = "Apple Juggler", [104] = "Mirror" }
        return id, names[id], 500 + id, id == 101
    end,
}
function PlayerHasToy(id) return OWNED_TOYS[id] == true end
toyGrid = addon:GetGrid(addon.TOY_GRID_ID)
function TRAY(grid)
    local item = grid.items[1]
    if not item then return "" end
    local out = {}
    for _, e in ipairs(item.flyout) do out[#out + 1] = e.kind .. ":" .. tostring(e.name) end
    return table.concat(out, ",")
end
""")
L.execute("addon:UpdateToyBar()")
check("a bar that is off reads nothing and switches no filter",
      L.eval("TRAY(toyGrid)") == "" and L.eval("#FLIPS") == 0)
L.execute("toyGrid.enabled = true CHANGED = addon:UpdateToyBar()")
check("on: one flyout button, owned toys only, by name",
      L.eval("TRAY(toyGrid)") == "toy:Apple Juggler,toy:Zebra Kite", L.eval("TRAY(toyGrid)"))
check("and the bar is laid out again", L.eval("CHANGED") is True)
check("Collected was switched on for the read and put back",
      L.eval("FLIPS[1] == true and FLIPS[2] == false and COLLECTED_SHOWN == false") is True)
check("the button is a flyout with the toys' slot key",
      L.eval("toyGrid.items[1].slotKey == 'toys' and #toyGrid.items[1].flyout == 2") is True)
check("toys seen are remembered account-wide",
      L.eval("SnapSnackDB.global.seenToys[101] == true and SnapSnackDB.global.seenToys[103] == true") is True)
L.execute("CHANGED = addon:UpdateToyBar()")
check("nothing new: no relayout, and no second read", L.eval("CHANGED") is False and L.eval("#FLIPS") == 2)
L.execute("FireEvent('TOYS_UPDATED')")
check("the Toy Box's own update straight after our read is not taken for a change",
      L.eval("#FLIPS") == 2)
L.execute("""
NOW = NOW + 5
TOY_FILTERED = {}
PENDING = {}
C_Timer.After = function(_, fn) table.insert(PENDING, fn) end
FireEvent('NEW_TOY_ADDED', 104)
OWNED_TOYS[104] = true SnapSnackDB.global.seenToys[104] = true
for _, fn in ipairs(PENDING) do fn() end
""")
check("a toy the filters hide now still shows from memory, and a new one joins",
      L.eval("TRAY(toyGrid)") == "toy:Apple Juggler,toy:Mirror,toy:Zebra Kite", L.eval("TRAY(toyGrid)"))
L.execute("C_ToyBox = nil PlayerHasToy = nil addon.InvalidateToys() addon:UpdateToyBar()")
check("a client with no Toy Box: an empty bar, no error", L.eval("TRAY(toyGrid)") == "")

L.execute("""
SUMMONED = {}
PETS = {
    ["BattlePet-1"] = { 40, nil, 1, false, "Siamese Cat", 201 },
    ["BattlePet-2"] = { 40, "Mr. Whiskers", 5, true, "Siamese Cat", 201 },
    ["BattlePet-3"] = { 41, nil, 3, false, "Ancona Chicken", 202 },
    ["BattlePet-4"] = { 42, nil, 1, false, "Lost Pet", 203 },
}
C_PetJournal = {
    GetOwnedPetIDs = function() return { "BattlePet-1", "BattlePet-2", "BattlePet-3", "BattlePet-4" } end,
    GetPetInfoByPetID = function(id)
        local p = PETS[id]
        return p[1], p[2], p[3], 0, 100, 1, p[4], p[5], p[6]
    end,
    PetIsRevoked = function(id) return id == "BattlePet-4" end,
    SummonPetByGUID = function(id) SUMMONED[#SUMMONED + 1] = id end,
}
petGrid = addon:GetGrid(addon.PET_GRID_ID)
petGrid.enabled = true
addon:UpdatePetBar()
""")
check("pets: one of each kind, the favorite copy, revoked ones left out",
      L.eval("TRAY(petGrid)") == "pet:Ancona Chicken,pet:Mr. Whiskers", L.eval("TRAY(petGrid)"))
L.execute("addon.SummonFlyoutPet(petGrid.items[1].flyout[2])")
check("clicking a pet summons that pet by its GUID", L.eval("SUMMONED[1]") == "BattlePet-2")
L.execute("""
FILTER = false
C_PetJournal.GetOwnedPetIDs = nil
C_PetJournal.IsFilterChecked = function() return FILTER end
C_PetJournal.SetFilterChecked = function(_, v) FILTER = v end
C_PetJournal.GetNumPets = function() return FILTER and 2 or 0 end
C_PetJournal.GetPetInfoByIndex = function(i)
    if i == 1 then return "BattlePet-3", 41, true, nil, 3, false, false, "Ancona Chicken", 202 end
    return nil, 43, false, nil, 1, false, false, "Unowned Toad", 204
end
addon.InvalidatePets()
addon:UpdatePetBar()
""")
check("without the owned list: the journal's list with Collected shown, then put back",
      L.eval("TRAY(petGrid)") == "pet:Ancona Chicken" and L.eval("FILTER") is False, L.eval("TRAY(petGrid)"))

L.execute("""
C_PetJournal = nil
COMPANIONS = { { 7380, "Siamese Cat", 10677, 301 } }
function GetNumCompanions(kind) return kind == "CRITTER" and #COMPANIONS or 0 end
function GetCompanionInfo(kind, i) local c = COMPANIONS[i] return c[1], c[2], c[3], c[4], false end
CALLED = nil
function CallCompanion(kind, i) CALLED = kind .. i end
addon.InvalidatePets()
addon:UpdatePetBar()
addon.SummonFlyoutPet(petGrid.items[1].flyout[1])
""")
check("an older client's companion list works too, and calls the pet",
      L.eval("TRAY(petGrid)") == "companion:Siamese Cat" and L.eval("CALLED") == "CRITTER1",
      L.eval("TRAY(petGrid)"))

L.execute("""
KNOWN = { [3413] = true, [2656] = true, [9787] = true, [99001] = true, [75] = true, [5555] = true }
function IsPlayerSpell(id) return KNOWN[id] == true end
C_TradeSkillUI = {
    GetRecipeInfo = function(id) if id == 5555 then return { recipeID = 5555 } end end,
    GetBaseProfessionInfo = function() return { professionName = PROFESSION } end,
    IsTradeSkillLinked = function() return LINKED end,
}
PROFESSION = "Bait and Tackle"
LINKED = false
craftGrid = addon:GetGrid(addon.CRAFTS_GRID_ID)
craftGrid.enabled = true
addon:UpdateCraftWindowBar()
""")
check("crafts: the window spells known (Cooking, Smelting), not Weaponsmith",
      L.eval("TRAY(craftGrid)") == "spell:Spell 2656,spell:Spell 3413", L.eval("TRAY(craftGrid)"))
L.execute("""
PRINTED = {}
NOW = NOW + 10
FireEvent("UNIT_SPELLCAST_SUCCEEDED", "player", "cast-1", 99001)
NOW = NOW + 0.3
FireEvent("TRADE_SKILL_SHOW")
""")
check("a window it didn't know is learned from the spell cast just before it opened",
      L.eval("TRAY(craftGrid)") == "spell:Spell 2656,spell:Spell 3413,spell:Spell 99001",
      L.eval("TRAY(craftGrid)"))
check("kept account-wide, and said in chat",
      L.eval("SnapSnackDB.global.craftWindowSpells[99001]") is True
      and any("learned" in p for p in L.eval("PRINTED").values()))
L.execute("""
KNOWN[99002] = true
NOW = NOW + 10
FireEvent("TRADE_SKILL_SHOW")
NOW = NOW + 0.5
FireEvent("UNIT_SPELLCAST_SUCCEEDED", "player", "cast-2", 99002)
""")
check("the window can open before the cast is reported, either order pairs",
      L.eval("SnapSnackDB.global.craftWindowSpells[99002]") is True)
def learns(setup, spell):
    L.execute("NOW = NOW + 10 " + setup +
              " FireEvent('UNIT_SPELLCAST_SUCCEEDED', 'player', 'c', %d) NOW = NOW + 0.2 FireEvent('TRADE_SKILL_SHOW')"
              " PROFESSION = 'Bait and Tackle' LINKED = false" % spell)
    return L.eval("SnapSnackDB.global.craftWindowSpells[%d] == true" % spell)
check("Auto Shot just before a window opened is not taken for it", learns("", 75) is False)
check("nor a recipe", learns("", 5555) is False)
L.execute("KNOWN[99003] = true KNOWN[99004] = true KNOWN[99005] = true")
check("nor anything while looking at someone else's profession", learns("LINKED = true", 99003) is False)
check("nor anything when the window is one already listed (Cooking)",
      learns("PROFESSION = 'Spell 3413'", 99004) is False)
L.execute("NOW = NOW + 10 FireEvent('UNIT_SPELLCAST_SUCCEEDED', 'player', 'c', 99005) NOW = NOW + 3 FireEvent('TRADE_SKILL_SHOW')")
check("nor a cast seconds before the window opened",
      L.eval("SnapSnackDB.global.craftWindowSpells[99005]") is None)
L.execute("KNOWN[99001] = nil addon.InvalidateCrafts() addon:UpdateCraftWindowBar()")
check("a learned window this character doesn't know is left off",
      "99001" not in L.eval("TRAY(craftGrid)"))

# The client gives strings a trim method; the mock doesn't.
L.execute('string.trim = string.trim or function(s) return (s:gsub("^%s+", ""):gsub("%s+$", "")) end')
err = None
try:
    L.execute('PRINTED = {} SlashCmdList["SNAPSNACK"]("crafts") SlashCmdList["SNAPSNACK"]("toys") SlashCmdList["SNAPSNACK"]("pets")')
except Exception as exc:
    err = str(exc)
check("/chair snack crafts, toys and pets answer without error", err is None, err)
L.execute('PRINTED = {} SlashCmdList["SNAPSNACK"]("crafts forget")')
check("/chair snack crafts forget clears the learned windows",
      L.eval("next(SnapSnackDB.global.craftWindowSpells) == nil") is True
      and any("forgot 2" in p for p in L.eval("PRINTED").values()), str(list(L.eval("PRINTED").values())))

L.execute("""
ATTRS = {}
local realCreate = CreateFrame
CreateFrame = function(ftype, name, parent, template)
    local f = realCreate(ftype, name, parent, template)
    if type(name) == "string" and name:find("Flyout") then
        local a = {}
        ATTRS[name] = a
        rawset(f, "SetAttribute", function(self, k, v) a[k] = v end)
    end
    return f
end
function TRAYBUTTON(n)
    local b = MOCK()
    rawset(b, "gridID", "toys")
    local entries = {}
    for i = 1, n do entries[i] = { kind = "toy", itemID = 900 + i, name = "Toy " .. i, icon = 1 } end
    entries[n].kind = "pet" entries[n].petID = "BattlePet-9"
    addon.ToggleFlyout(b, entries)
    return b
end
SMALL = TRAYBUTTON(3)
BIG = TRAYBUTTON(30)
""")
check("a short tray stays one column, the size it always was",
      L.eval("SMALL.flyoutFrame._w == 36 + 8 and SMALL.flyoutFrame._h == 3 * 36 + 2 * 2 + 8") is True,
      str((L.eval("SMALL.flyoutFrame._w"), L.eval("SMALL.flyoutFrame._h"))))
check("a long one wraps into columns of ten",
      L.eval("BIG.flyoutFrame._w == 3 * 36 + 2 * 2 + 8 and BIG.flyoutFrame._h == 10 * 36 + 9 * 2 + 8") is True,
      str((L.eval("BIG.flyoutFrame._w"), L.eval("BIG.flyoutFrame._h"))))
check("a toy button uses the toy by item ID",
      L.eval("ATTRS['SnapSnackFlyouttoys_1'].type == 'toy' and ATTRS['SnapSnackFlyouttoys_1'].toy == 901") is True)
check("a pet button has no secure action (it summons from its click)",
      L.eval("ATTRS['SnapSnackFlyouttoys_30'].type == nil and ATTRS['SnapSnackFlyouttoys_30'].toy == nil") is True)

print("-- flyout buttons stay in color; favorites sit next to the button")
L.execute("""
COLLECTED_SHOWN = true
TOY_FILTERED = { 201, 202, 203 }
OWNED_TOYS = { [201] = true, [202] = true, [203] = true }
TOY_NAMES = { [201] = "Abacus", [202] = "Bubble Wand", [203] = "Cricket Cage" }
C_ToyBox = {
    GetCollectedShown = function() return true end,
    SetCollectedShown = function() end,
    GetNumFilteredToys = function() return #TOY_FILTERED end,
    GetToyFromIndex = function(i) return TOY_FILTERED[i] end,
    -- The game's own favorite: no longer what orders the tray.
    GetToyInfo = function(id) return id, TOY_NAMES[id], 600 + id, id == 203 end,
}
function PlayerHasToy(id) return OWNED_TOYS[id] == true end
SnapSnackDB.global.seenToys = {}
toyGrid.enabled = true
addon.InvalidateToys()
addon:UpdateToyBar()
addon:UpdateAllGrids()
BAR = addon.itemButtons.toys[1]
COUNT = {}
rawset(BAR.count, "SetTextColor", function(_, r, g, b) COUNT.r, COUNT.g, COUNT.b = r, g, b end)
rawset(BAR.count, "SetText", function(_, t) COUNT.text = t end)
rawset(BAR.icon, "SetDesaturated", function(_, d) COUNT.grey = d end)
addon:RefreshLiveState()
""")
check("a bag or buff change no longer draws the flyout as an empty stack (red 0, greyed)",
      L.eval("COUNT.text") == 3 and L.eval("COUNT.r == 1 and COUNT.g == 1 and COUNT.b == 1") is True
      and L.eval("COUNT.grey") is False,
      str((L.eval("COUNT.text"), L.eval("COUNT.g"), L.eval("COUNT.grey"))))
L.execute("addon:UpdateAllGrids()")
check("and a full redraw draws it the same", L.eval("COUNT.text") == 3 and L.eval("COUNT.g") == 1)
check("the toys tray lists by name; the Toy Box's own favorite doesn't reorder it",
      L.eval("TRAY(toyGrid)") == "toy:Abacus,toy:Bubble Wand,toy:Cricket Cage", L.eval("TRAY(toyGrid)"))
L.execute("""
POINTS_OF = {}
local realCreate = CreateFrame
CreateFrame = function(ftype, name, parent, template)
    local f = realCreate(ftype, name, parent, template)
    if type(name) == "string" and name:find("Flyout") then
        rawset(f, "SetPoint", function(self, a, rel, b, x, y) POINTS_OF[name] = { x = x, y = y } end)
    end
    return f
end
addon.ToggleFlyout(BAR)
TRAY_OPEN = BAR.flyoutFrame
addon.ToggleFlyoutFavorite(toyGrid.items[1].flyout[3])
""")
check("middle-click favorites a toy: it moves first in the tray",
      L.eval("TRAY(toyGrid)") == "toy:Cricket Cage,toy:Abacus,toy:Bubble Wand", L.eval("TRAY(toyGrid)"))
check("and is saved account-wide", L.eval("SnapSnackDB.global.flyoutFavorites.toys[203]") is True)
check("the open tray is redrawn in place, not closed",
      L.eval("TRAY_OPEN:IsShown()") is True)
check("the first entry sits in the row touching the button (the bottom one)",
      L.eval("POINTS_OF['SnapSnackFlyouttoys_1'].y == -4 - 2 * (36 + 2)") is True,
      str(L.eval("POINTS_OF['SnapSnackFlyouttoys_1'] and POINTS_OF['SnapSnackFlyouttoys_1'].y")))
check("the last one furthest away (the top)",
      L.eval("POINTS_OF['SnapSnackFlyouttoys_3'].y == -4") is True)
check("middle-click does nothing secure on a toy (it doesn't use it)",
      L.eval("ATTRS['SnapSnackFlyouttoys_1'].type3 == 'macro' and ATTRS['SnapSnackFlyouttoys_1'].macrotext3 == ''") is True)
L.execute("addon.ToggleFlyoutFavorite(toyGrid.items[1].flyout[1])")
check("middle-click again un-favorites it",
      L.eval("TRAY(toyGrid)") == "toy:Abacus,toy:Bubble Wand,toy:Cricket Cage"
      and L.eval("SnapSnackDB.global.flyoutFavorites.toys[203]") is None, L.eval("TRAY(toyGrid)"))
L.execute("""
GetNumCompanions = nil
C_PetJournal = {
    GetOwnedPetIDs = function() return { "BattlePet-1", "BattlePet-3" } end,
    GetPetInfoByPetID = function(id) local p = PETS[id] return p[1], p[2], p[3], 0, 100, 1, p[4], p[5], p[6] end,
    SummonPetByGUID = function(id) SUMMONED[#SUMMONED + 1] = id end,
}
SUMMONED = {}
addon.InvalidatePets()
addon:UpdatePetBar()
addon.ToggleFlyoutFavorite(petGrid.items[1].flyout[2])
""")
check("pets: middle-click favorites one, by kind of pet, and it moves first",
      L.eval("TRAY(petGrid)") == "pet:Siamese Cat,pet:Ancona Chicken"
      and L.eval("SnapSnackDB.global.flyoutFavorites.pets['40']") is True, L.eval("TRAY(petGrid)"))
check("favoriting a pet doesn't summon it", L.eval("#SUMMONED") == 0)
L.execute("addon.InvalidateCrafts() addon:UpdateCraftWindowBar()")
check("crafts can't be favorited (no middle-click no-op on them)",
      L.eval("craftGrid.items[1].flyout[1].canFavorite") is None)

print("-- the favorite mark is a star")
check("favorites are marked with the raid target star texture",
      "UI-RaidTargetingIcon_1" in io.open("ChairSnack/Grid.lua", encoding="utf-8").read())

print("-- tray column height, balanced")
L.execute("""
function TRAYOF(n, rowsSetting)
    toyGrid.flyoutRows = rowsSetting
    local entries = {}
    for i = 1, n do entries[i] = { kind = "toy", itemID = 700 + i, name = "T" .. i, icon = 1, canFavorite = true } end
    local b = MOCK()
    rawset(b, "gridID", "toys")
    rawset(b, "itemData", { flyout = entries, nearestFirst = true })
    POINTS_OF = {}
    addon.ToggleFlyout(b, entries)
    local cols = {}
    for i = 1, n do
        local p = POINTS_OF["SnapSnackFlyouttoys_" .. i]
        local col = math.floor((p.x - 4) / 38 + 0.5) + 1
        cols[col] = (cols[col] or 0) + 1
    end
    addon.CloseFlyout()
    return table.concat(cols, ","), b.flyoutFrame._h
end
""")
check("the default: ten tall, 25 toys make columns of 9, 8 and 8",
      L.eval("(TRAYOF(25, 10))") == "9,8,8", L.eval("(TRAYOF(25, 10))"))
check("set to 4: 10 toys make 4, 3 and 3", L.eval("(TRAYOF(10, 4))") == "4,3,3", L.eval("(TRAYOF(10, 4))"))
check("set to 30: 25 toys stay one column", L.eval("(TRAYOF(25, 30))") == "25")
check("the tray is as tall as its tallest column",
      L.eval("select(2, TRAYOF(10, 4))") == 4 * 36 + 3 * 2 + 8)
L.execute("TRAYOF(5, 2) FIRST = POINTS_OF")
L.execute("TRAYOF(5, 2)")
check("the first entry is at the bottom of the first column, next to the button",
      L.eval("POINTS_OF['SnapSnackFlyouttoys_1'].x == 4 and POINTS_OF['SnapSnackFlyouttoys_1'].y == -4 - 1 * 38") is True)
check("the bar keeps its column height setting by default",
      L.eval("addon.toyGridDefaults.flyoutRows") == 10)

print("-- slow fall items on the teleport bar")
L.execute("""
ITEMS[18986] = { name = "Ultrasafe Transporter: Gadgetzan", class = "Miscellaneous", sub = "Junk", level = 1, icon = 110 }
ITEMS[9404] = { name = "Olaf's All Purpose Shield", class = "Armor", sub = "Shields", level = 1, icon = 111, equip = "INVTYPE_SHIELD" }
ITEMS[260810] = { name = "SAF-T Disposable Parachute", class = "Consumable", sub = "Other", level = 1, icon = 112 }
ITEMS[10518] = { name = "Parachute Cloak", class = "Armor", sub = "Cloth", level = 1, icon = 113, equip = "INVTYPE_CLOAK" }
ITEMS[77777] = { name = "Some Other Glider", class = "Miscellaneous", sub = "Junk", level = 1, icon = 114 }
ITEMS[88888] = { name = "Cloak of Fire", class = "Armor", sub = "Cloth", level = 1, icon = 115, equip = "INVTYPE_CLOAK" }
function GetItemInfoInstant(id)
    local item = ITEMS[tonumber(id)]
    if not item then return nil end
    return tonumber(id), "", "", item.equip or "", item.icon, 0, 5
end
function GetItemSpell(id)
    if id == 10518 or id == 77777 then return "Parachute", 12438 end
    if id == 88888 then return "Fire Shield", 500 end
    if id == 9404 or id == 260810 then return "Slow Fall", 12000 + id end
    return nil
end
WORN = {}
function GetInventoryItemID(unit, slot) return WORN[slot] end
tele = addon:GetGrid(addon.TELEPORT_GRID_ID)
tele.enabled = true
function SLOWFALL()
    addon:UpdateTeleportBar()
    local out = {}
    for _, item in ipairs(tele.items) do
        if addon.SLOWFALL_ITEM_IDS[item.itemID] or item.itemID == 77777 or item.itemID == 88888 then
            out[#out + 1] = item.itemID .. "=" .. tostring(item.macrotext) .. "/" .. tostring(item.hideCount)
        end
    end
    return table.concat(out, " ")
end
BAGS[0] = { 9404, 260810, 77777, 88888 }
""")
check("no transporter: no slow fall items", L.eval("SLOWFALL()") == "", L.eval("SLOWFALL()"))
L.execute("BAGS[0] = { 9404, 260810, 77777, 88888, 18986 }")
got = L.eval("SLOWFALL()")
check("with a transporter: Olaf's shield, the SAF-T parachute and anything casting the cloak's spell",
      got == "9404=/equip Olaf's All Purpose Shield/true 77777=nil/false 260810=nil/false", got)
check("a cloak with some other use effect is not slow fall", "88888" not in got)
L.execute("BAGS[0] = { 260810, 77777, 88888, 18986 } WORN[17] = 9404")
got = L.eval("SLOWFALL()")
check("the shield worn: the button uses it", got.startswith("9404=/use Olaf's All Purpose Shield/true"), got)
check("the readout only says 'equip first' for what needs equipping",
      L.eval("(function() for _, e in ipairs(addon.teleportSelection.parachute) do "
             "if e.needsEquip then return e.name end end return 'none' end)()") == "none")

print("-- profession icons follow the specialisation")
L.execute("""
SPELL_ICONS = { [9785] = 1001, [9787] = 1002, [17040] = 1003, [10662] = 2001, [10656] = 2002,
                [2550] = 3001 }
KNOWN = { [9785] = true, [9787] = true, [17040] = true, [10662] = true, [2550] = true }
function IsPlayerSpell(id) return KNOWN[id] == true end
addon.InvalidateCrafts()
addon:UpdateCraftWindowBar()
function ICONOF(name)
    for _, e in ipairs(craftGrid.items[1].flyout) do if e.name == name then return e.icon end end
end
""")
check("a Master Hammersmith's Blacksmithing shows the Master Hammersmith icon, not Weaponsmith's",
      L.eval("ICONOF('Spell 9785')") == 1003, L.eval("ICONOF('Spell 9785')"))
check("it still casts Blacksmithing", L.eval("(function() for _, e in ipairs(craftGrid.items[1].flyout) do "
      "if e.icon == 1003 then return e.spellID end end end)()") == 9785)
check("a Leatherworker with no specialisation: the Leatherworking icon",
      L.eval("ICONOF('Spell 10662')") == 2001)
L.execute("KNOWN[10656] = true addon.InvalidateCrafts() addon:UpdateCraftWindowBar()")
check("learn Dragonscale and the icon follows", L.eval("ICONOF('Spell 10662')") == 2002)
check("a profession with no specialisations keeps its own icon", L.eval("ICONOF('Spell 2550')") == 3001)
L.execute("""
C_TradeSkillUI = { GetRecipeRequirements = function(id) if id == 3328 then return { { name = "Anvil", met = true } } end return {} end }
local bar = addon:GetGrid(addon.CRAFT_GRID_ID)
bar.enabled = true
bar.autoSlots.anvil = true
CHANGED_A = addon:UpdateCraftingBar()
ANVIL_ICON = bar.items[1] and bar.items[1].iconOverride
KNOWN[17040] = nil
CHANGED_B = addon:UpdateCraftingBar()
ANVIL_ICON_B = bar.items[1] and bar.items[1].iconOverride
""")
check("the crafting bar's anvil button: the specialisation's icon too", L.eval("ANVIL_ICON") == 1003, L.eval("ANVIL_ICON"))
check("and a different specialisation redraws the bar",
      L.eval("ANVIL_ICON_B") == 1002 and L.eval("CHANGED_B") is True)

print("ALL OK" if not failures else "%d FAILED" % len(failures))
sys.exit(1 if failures else 0)
