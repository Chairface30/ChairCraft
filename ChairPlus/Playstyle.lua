-- ChairPlus Playstyle.lua
-- Preselect your group type when you list in the group finder.
--
-- Listing yourself or your group asks for a group type: Learning, Relaxed,
-- Competitive or Carry Offered (the finder's "playstyle"). Each character
-- keeps its own pick, on the Groups & people page beside the group role, and
-- the listing page starts at it. It is a starting point, not a lock: pick
-- another before posting and that one stands until the page is closed.
--
-- Where this client keeps the choice is not in Blizzard's published Classic
-- Era code: the Vanilla-style listing page there has no group type at all.
-- Forever added it, most likely ported from retail, where the entry creation
-- frame keeps it in self.generalPlaystyle (Enum.LFGEntryGeneralPlaystyle:
-- 1 Learning, 2 FunRelaxed, 3 FunSerious, 4 Expert), sets it through
-- LFGListEntryCreation_OnPlayStyleSelectedInternal and shows it in a
-- PlayStyleDropdown. So the listing frames are searched rather than named,
-- and the first of these that works is used:
--   1. retail's own setter, on retail's entry creation frame;
--   2. a Set...Playstyle method on the frame that keeps the value;
--   3. the generalPlaystyle field itself, then the dropdown redrawn;
--   4. a button labelled with the group type's name, clicked.
-- An active listing being edited is left alone: it already has a type.
-- "/chair plus playstyle", with the listing page open, says what was found.
--
-- Not yet confirmed in game (2026-12-17).

local suiteName, Chaircraft = ...
local ns = Chaircraft.ChairPlus

local PLAYSTYLES = {
    { value = "NONE",        text = "none" },
    { value = "LEARNING",    text = "Learning" },
    { value = "RELAXED",     text = "Relaxed" },
    { value = "COMPETITIVE", text = "Competitive" },
    { value = "CARRY",       text = "Carry offered" },
}
ns.PLAYSTYLES = PLAYSTYLES

local NAMES = {}
for _, p in ipairs(PLAYSTYLES) do NAMES[p.value] = p.text end

-- The finder's own numbers, and the Enum member each goes by.
local ORDER = { "LEARNING", "RELAXED", "COMPETITIVE", "CARRY" }
local ENUM_KEYS = { LEARNING = "Learning", RELAXED = "FunRelaxed", COMPETITIVE = "FunSerious", CARRY = "Expert" }

local enabled
local log = {}
local lastResult
local appliedThisShow = false
local hookedFrames = {}
local hookedGlobals = {}

local function Try(fn, ...)
    if type(fn) ~= "function" then return nil end
    local ok, a, b = pcall(fn, ...)
    if ok then return a, b end
    return nil
end

local function Note(line)
    lastResult = line
    log[#log + 1] = string.format("%.1f %s", ns.Num(Try(_G.GetTime)) or 0, line)
    while #log > 12 do table.remove(log, 1) end
end

-------------------------------------------------------------------------------
-- The group type picked for this character
-------------------------------------------------------------------------------

local function CharKey()
    local key = ns.CharacterKey()
    if key then return key end
    local name = ns.Text(Try(_G.UnitName, "player"))
    return name and ("name:" .. name) or nil
end

local function Store()
    local profile = ns.Profile()
    if type(profile.playstyleByChar) ~= "table" then profile.playstyleByChar = {} end
    return profile.playstyleByChar
end

function ns.PlaystyleGet()
    local key = CharKey()
    local value = key and Store()[key]
    return NAMES[value] and value or "NONE"
end

local Apply

function ns.PlaystyleSet(value)
    local key = CharKey()
    if not key or not NAMES[value] then return end
    Store()[key] = (value ~= "NONE") and value or nil
    -- Picked with the listing page open: it takes effect there now.
    appliedThisShow = false
    if enabled and value ~= "NONE" and ns.After then ns.After(0, function() Apply("picked") end) end
end

-- The number the finder uses for a group type, from its Enum when it has one.
local function Number(value)
    local enum = _G.Enum and _G.Enum.LFGEntryGeneralPlaystyle
    local fromEnum = type(enum) == "table" and ns.Num(enum[ENUM_KEYS[value] or ""])
    if fromEnum then return fromEnum end
    for i, v in ipairs(ORDER) do
        if v == value then return i end
    end
    return nil
end

-- What the game calls each group type, in this client's language first.
local function Labels(value)
    local i
    for n, v in ipairs(ORDER) do if v == value then i = n end end
    local out = {}
    local function Add(text)
        text = ns.Text(text)
        if text and text ~= "" then out[#out + 1] = text:lower() end
    end
    if i then
        Add(_G["GROUP_FINDER_GENERAL_PLAYSTYLE" .. i])
        if type(_G.GetGeneralPlaystyleString) == "function" then
            Add(Try(_G.GetGeneralPlaystyleString, Number(value)))
        end
    end
    Add(NAMES[value])
    if value == "CARRY" then Add("Carry Offered") end
    return out
end

-------------------------------------------------------------------------------
-- Finding the control on the listing page
-------------------------------------------------------------------------------

local function IsFrame(t)
    return type(t) == "table" and type(t.GetObjectType) == "function"
end

local function Shown(frame)
    return IsFrame(frame) and Try(frame.IsVisible, frame) and true or false
end

-- The frames that list you: the Vanilla-style listing page, and retail's
-- entry creation frame in case this client has that one instead.
local function Roots()
    local out = {}
    local listing = _G.LFGListingFrame
    if IsFrame(listing) then out[#out + 1] = { frame = listing, path = "LFGListingFrame" } end
    local list = _G.LFGListFrame
    if IsFrame(list) and IsFrame(list.EntryCreation) then
        out[#out + 1] = { frame = list.EntryCreation, path = "LFGListFrame.EntryCreation" }
    end
    return out
end

-- Every frame under root that a key leads to, with its path, a few levels
-- down. Keys are what Blizzard's parentKey makes; children without one are
-- reached through GetChildren.
local function Walk(root, path, visit)
    local seen = {}
    local function Step(frame, at, depth)
        if seen[frame] or depth > 4 then return end
        seen[frame] = true
        if visit(frame, at) then return true end
        for key, value in pairs(frame) do
            -- Only the frame's own children: a key pointing elsewhere (an
            -- owner, UIParent) would walk half the interface.
            if type(key) == "string" and IsFrame(value) and not seen[value]
               and Try(value.GetParent, value) == frame then
                if Step(value, at .. "." .. key, depth + 1) then return true end
            end
        end
        local ok, children = pcall(function() return { frame:GetChildren() } end)
        if ok then
            for n, child in ipairs(children) do
                if not seen[child] then
                    if Step(child, at .. ":child" .. n, depth + 1) then return true end
                end
            end
        end
    end
    Step(root, path, 0)
end

local function HasPlay(key)
    return type(key) == "string" and key:lower():find("playstyle", 1, true) ~= nil
end

-- A playstyle dropdown, not some other frame with playstyle in its name (a
-- row of radio buttons, say, which is clicked instead).
local function IsDropdown(key, value)
    if not (HasPlay(key) and IsFrame(value)) then return false end
    local lower = key:lower()
    if lower:find("dropdown", 1, true) or lower:find("menu", 1, true) then return true end
    local kind = Try(value.GetObjectType, value)
    return kind == "DropdownButton" or type(value.GenerateMenu) == "function"
end

-- What holds the group type: { holder, holderPath, dropdown, dropdownPath, setter }.
local function Find()
    local found = {}
    for _, root in ipairs(Roots()) do
        if Shown(root.frame) then
            Walk(root.frame, root.path, function(frame, at)
                if not found.holder and rawget(frame, "generalPlaystyle") ~= nil then
                    found.holder, found.holderPath = frame, at
                end
                for key, value in pairs(frame) do
                    if not found.dropdown and IsDropdown(key, value) then
                        found.dropdown, found.dropdownPath = value, at .. "." .. key
                        -- The frame with the dropdown keeps the value, as in retail.
                        if not found.holder then found.holder, found.holderPath = frame, at end
                    end
                end
                return false
            end)
            if found.holder then found.root = root break end
        end
    end
    if found.holder then
        for key, value in pairs(found.holder) do
            if type(value) == "function" and HasPlay(key) then
                local lower = key:lower()
                if lower:find("^set") or lower:find("select") then found.setter = key break end
            end
        end
    end
    return found
end

-- A button showing one of these labels, for a page built from radio buttons.
local function FindButton(labels)
    local want = {}
    for _, label in ipairs(labels) do want[label] = true end
    local hit
    for _, root in ipairs(Roots()) do
        if Shown(root.frame) then
            Walk(root.frame, root.path, function(frame, at)
                local kind = Try(frame.GetObjectType, frame)
                if kind == "CheckButton" or kind == "Button" then
                    local text = ns.Text(Try(frame.GetText, frame))
                    if not text then
                        local fs = frame.Text or frame.text or frame.Label or frame.label
                        text = IsFrame(fs) and ns.Text(Try(fs.GetText, fs)) or nil
                    end
                    if text and want[text:lower()] and Shown(frame) then
                        hit = { button = frame, path = at }
                        return true
                    end
                end
            end)
            if hit then return hit end
        end
    end
    return nil
end

-- The group type the page shows now, as one of ORDER, or "NONE".
local function Current(found)
    local n = found.holder and ns.Num(rawget(found.holder, "generalPlaystyle"))
    if n then
        for _, value in ipairs(ORDER) do
            if Number(value) == n then return value end
        end
        return "NONE"
    end
    local dd = found.dropdown
    if dd then
        local fs = IsFrame(dd.Text) and dd.Text or nil
        local text = ns.Text(fs and Try(fs.GetText, fs) or Try(dd.GetText, dd))
        if text then
            for _, value in ipairs(ORDER) do
                for _, label in ipairs(Labels(value)) do
                    if text:lower() == label then return value end
                end
            end
        end
        return "NONE"
    end
    -- Radio buttons: the one ticked.
    for _, value in ipairs(ORDER) do
        local hit = FindButton(Labels(value))
        if hit and Try(hit.button.GetChecked, hit.button) then return value end
    end
    return "NONE"
end

local function Refresh(found)
    local dd = found.dropdown
    if dd then
        if type(dd.GenerateMenu) == "function" then Try(dd.GenerateMenu, dd)
        elseif type(dd.SignalUpdate) == "function" then Try(dd.SignalUpdate, dd) end
    end
    local holder = found.holder
    for _, name in ipairs({ "UpdateValidState", "UpdatePostButtonEnableState", "UpdatePostButton" }) do
        if type(holder[name]) == "function" then Try(holder[name], holder) end
    end
    if type(_G.LFGListEntryCreation_UpdateValidState) == "function" and found.root
       and found.root.path == "LFGListFrame.EntryCreation" then
        Try(_G.LFGListEntryCreation_UpdateValidState, holder)
    end
end

-- Sets the page to value; returns how, or nil and why not.
local function SetOn(found, value)
    local n = Number(value)
    local holder = found.holder
    if holder then
        local retail = _G.LFGListEntryCreation_OnPlayStyleSelectedInternal
        if type(retail) == "function" and found.root and found.root.path == "LFGListFrame.EntryCreation" then
            if pcall(retail, holder, n) then Refresh(found) return "retail setter" end
        end
        if found.setter and pcall(holder[found.setter], holder, n) then
            Refresh(found)
            return found.setter
        end
        if rawget(holder, "generalPlaystyle") ~= nil or found.dropdown then
            holder.generalPlaystyle = n
            Refresh(found)
            return "generalPlaystyle field"
        end
    end
    local hit = FindButton(Labels(value))
    if hit and pcall(hit.button.Click, hit.button) then return "clicked " .. hit.path end
    return nil, "no group type control found on the listing page"
end

function Apply(why)
    if not enabled then return end
    local want = ns.PlaystyleGet()
    if want == "NONE" then return end
    -- Editing a listing already up: it keeps the type it was posted with.
    local list = _G.C_LFGList
    if list and Try(list.HasActiveEntryInfo) then return end
    local found = Find()
    local have = Current(found)
    -- Once set for this showing of the page, only a page that has gone back
    -- to no type is set again: a type you picked yourself stands.
    if appliedThisShow and have ~= "NONE" then return end
    if have == want then
        appliedThisShow = true
        return
    end
    local how, err = SetOn(found, want)
    if how then
        appliedThisShow = true
        local now = Current(Find())
        Note(string.format("%s: set %s by %s (reads back as %s)", why, NAMES[want], how, NAMES[now] or now))
    else
        Note(why .. ": " .. err)
    end
end

-------------------------------------------------------------------------------
-- Hooking the pages as they appear
-------------------------------------------------------------------------------

local function Soon(why)
    return function()
        if enabled and ns.After then ns.After(0, function() Apply(why) end) end
    end
end

local function HookFrames()
    for _, root in ipairs(Roots()) do
        local frame = root.frame
        if not hookedFrames[frame] then
            hookedFrames[frame] = true
            pcall(frame.HookScript, frame, "OnShow", function()
                appliedThisShow = false
                Soon("opened")()
            end)
            pcall(frame.HookScript, frame, "OnHide", function() appliedThisShow = false end)
            -- What resets the page while it is open: picking a category or an
            -- activity, clearing it.
            for _, method in ipairs({ "SetCategorySelection", "ClearUI", "ClearCategorySelection",
                                      "UpdateFrameView", "SetEditMode" }) do
                if type(frame[method]) == "function" then
                    pcall(hooksecurefunc, frame, method, Soon(method))
                end
            end
        end
    end
    for _, name in ipairs({ "LFGListEntryCreation_Show", "LFGListEntryCreation_Clear" }) do
        if not hookedGlobals[name] and type(_G[name]) == "function" then
            hookedGlobals[name] = true
            pcall(hooksecurefunc, name, Soon(name))
        end
    end
end

local driver

ns.RegisterModule("autoPlaystyle", {
    title = "Pick my group type when listing",
    desc = "Starts the group finder's listing page at this character's group type: Learning, Relaxed, Competitive or Carry offered.",
    Apply = function(on)
        enabled = on and true or false
        if not driver then
            driver = CreateFrame("Frame")
            driver:SetScript("OnEvent", function()
                if enabled then pcall(HookFrames) end
            end)
        end
        if enabled then
            -- The finder may load with its own addon, after this one.
            for _, event in ipairs({ "ADDON_LOADED", "PLAYER_LOGIN" }) do
                pcall(driver.RegisterEvent, driver, event)
            end
            pcall(HookFrames)
        else
            driver:UnregisterAllEvents()
        end
    end,
})

-- /chair plus playstyle
function ns.ProbePlaystyle()
    ns.Print("Option:", ns.IsEnabled("autoPlaystyle") and "on"
            or "|cffff5555OFF|r (tick \"Pick my group type when listing\")",
        "- picked for this character:", NAMES[ns.PlaystyleGet()])
    local enum = _G.Enum and _G.Enum.LFGEntryGeneralPlaystyle
    local parts = {}
    if type(enum) == "table" then
        for k, v in pairs(enum) do parts[#parts + 1] = tostring(k) .. "=" .. tostring(v) end
        table.sort(parts)
    end
    ns.Print("Enum.LFGEntryGeneralPlaystyle:", #parts > 0 and table.concat(parts, ", ") or "none")
    local list = _G.C_LFGList
    if type(list) == "table" then
        local fns = {}
        for k in pairs(list) do
            if type(k) == "string" and k:lower():find("play", 1, true) then fns[#fns + 1] = k end
        end
        table.sort(fns)
        ns.Print("C_LFGList playstyle functions:", #fns > 0 and table.concat(fns, ", ") or "none",
            "- listing up:", Try(list.HasActiveEntryInfo) and "yes" or "no")
    end
    for _, root in ipairs(Roots()) do
        ns.Print(root.path .. ":", Shown(root.frame) and "showing" or "not showing",
            "- hooked:", hookedFrames[root.frame] and "yes" or "no")
        -- Every key on the page that says playstyle, to name what this client uses.
        local hits = {}
        Walk(root.frame, root.path, function(frame, at)
            for key, value in pairs(frame) do
                if HasPlay(key) then hits[#hits + 1] = at .. "." .. key .. "=" .. type(value)
                    .. (type(value) ~= "table" and type(value) ~= "function" and ("(" .. tostring(value) .. ")") or "") end
            end
            return #hits >= 20
        end)
        ns.Print("  playstyle keys:", #hits > 0 and table.concat(hits, ", ") or "none")
    end
    local found = Find()
    ns.Print("Found:", found.holder and ("value on " .. found.holderPath) or "no value holder",
        "- dropdown:", found.dropdownPath or "none",
        "- setter:", found.setter or "none",
        "- shows now:", NAMES[Current(found)])
    local want = ns.PlaystyleGet()
    if want ~= "NONE" and not found.holder then
        local hit = FindButton(Labels(want))
        ns.Print("Button for " .. NAMES[want] .. ":", hit and hit.path or "none")
    end
    ns.Print("Last:", lastResult or "nothing yet")
    for _, line in ipairs(log) do ns.Print("  " .. line) end
end
