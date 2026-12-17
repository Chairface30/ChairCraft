-- SnapSnack Flyouts.lua
-- Three flyout bars, each one button that fans out into a tray:
--
-- Toys    -- every toy in the Toy Box you own
-- Pets    -- every companion pet you own, one per kind
-- Crafts  -- every profession window you can open: Cooking, Smelting,
--            Alchemy..., and any other the game has (Forever's own) once
--            you have opened it
--
-- The trays are built by Grid.lua's flyout code, the same one the mage portals
-- use. A tray can't open in combat: its buttons are secure.
--
-- Toys and pets come from the Toy Box and the Pet Journal, which only hand out
-- what their own filters show. "Collected" is switched on for the moment of the
-- read when it is off, and put back straight away; the other filters are left
-- alone. Every toy seen is remembered account-wide, so one hidden by a filter
-- later still shows.
--
-- Profession windows: the known ones are listed by spell ID. A window the list
-- doesn't know is learned the first time you open it: the spell you cast just
-- before the professions window opened is the one that opens it. Learned
-- spells are kept account-wide; /chair snack crafts forget clears them.

local suiteName, Chaircraft = ...
local addon = Chaircraft.ChairSnack

local GetSpellInfo = addon.GetSpellInfo
local GetItemInfo = addon.GetItemInfo
local GetItemInfoInstant = addon.GetItemInfoInstant
local GetContainerNumSlots = addon.GetContainerNumSlots
local GetContainerItemID = addon.GetContainerItemID

addon.TOY_SLOT_KEY = "toys"
addon.PET_SLOT_KEY = "pets"
addon.CRAFTS_SLOT_KEY = "craftWindows"

-- What each bar found, for /chair snack toys|pets|crafts and the options pages.
-- [gridID] = { count = n, source = "how it was read", note = "why not" }
addon.flyoutSelection = {}

-------------------------------
-- Helpers
-------------------------------

local function Call(fn, ...)
    if type(fn) ~= "function" then return false end
    return pcall(fn, ...)
end

local function IsSecret(value)
    local check = _G.issecretvalue
    if type(check) ~= "function" then return false end
    local ok, secret = pcall(check, value)
    return ok and secret == true
end

local function Known(spellID)
    for _, name in ipairs({ "IsPlayerSpell", "IsSpellKnown" }) do
        local ok, known = Call(_G[name], spellID)
        if ok and known then return true end
    end
    return false
end

local function Now()
    return (GetTime and GetTime()) or 0
end

local function ByName(a, b)
    if (a.favorite and true or false) ~= (b.favorite and true or false) then
        return a.favorite and true or false
    end
    local an, bn = (a.name or ""):lower(), (b.name or ""):lower()
    if an ~= bn then return an < bn end
    return (a.sortID or 0) < (b.sortID or 0)
end

-- Favorites, picked by middle-clicking in the tray. ChairCraft's own and
-- account-wide: [list][key] = true, toys by item ID, pets by kind of pet.
-- Kept apart from the Toy Box's and Pet Journal's favorites, which work for
-- every source of pets this has to read and can't be missing.
local function Favorites(list)
    local global = addon:GetGlobal()
    if not global then return {} end
    if type(global.flyoutFavorites) ~= "table" then global.flyoutFavorites = {} end
    local favorites = global.flyoutFavorites
    if type(favorites[list]) ~= "table" then favorites[list] = {} end
    return favorites[list]
end

-- A list's identity, for telling whether the bar has to be laid out again.
local function Signature(entries)
    local parts = {}
    for i, entry in ipairs(entries) do
        parts[i] = tostring(entry.kind) .. ":" .. tostring(entry.itemID or entry.petID
            or entry.spellID or "") .. ":" .. tostring(entry.name) .. ":" .. tostring(entry.icon)
            .. ":" .. tostring(entry.favorite == true)
    end
    return table.concat(parts, "|")
end

-- A filter switched on for a read fires the journal's own update event. That
-- event is ignored for a moment afterwards, so a read can't set off another.
local quietUntil = { toys = 0, pets = 0 }

-------------------------------
-- Toys
-------------------------------

local cachedToys

function addon.InvalidateToys()
    cachedToys = nil
end

local function ToyBox()
    local T = _G.C_ToyBox
    return type(T) == "table" and T or nil
end

local function HasToy(itemID)
    local ok, has = Call(_G.PlayerHasToy, itemID)
    return ok and has == true
end

local function ScanToys()
    local T = ToyBox()
    if not T or type(_G.PlayerHasToy) ~= "function" then
        return {}, { source = "none", note = "this client has no Toy Box" }
    end

    local global = addon:GetGlobal()
    local seen = global and global.seenToys
    if global and type(seen) ~= "table" then
        seen = {}
        global.seenToys = seen
    end

    local ids, found = {}, {}
    local function Add(itemID)
        if type(itemID) == "number" and itemID > 0 and not found[itemID]
            and HasToy(itemID) then
            found[itemID] = true
            ids[#ids + 1] = itemID
        end
    end

    -- Collected toys on for the read, if the Toy Box has them hidden.
    local flipped = false
    local okShown, shown = Call(T.GetCollectedShown)
    if okShown and shown == false and type(T.SetCollectedShown) == "function" then
        quietUntil.toys = Now() + 1
        flipped = Call(T.SetCollectedShown, true)
        Call(T.ForceToyRefilter)
    end

    local okN, count = Call(T.GetNumFilteredToys)
    if okN and type(count) == "number" then
        for index = 1, count do
            local okI, itemID = Call(T.GetToyFromIndex, index)
            if okI then Add(itemID) end
        end
    end

    if flipped then
        quietUntil.toys = Now() + 1
        Call(T.SetCollectedShown, false)
        Call(T.ForceToyRefilter)
    end

    -- Toys seen before that the filters hid this time.
    for itemID in pairs(seen or {}) do Add(itemID) end

    local entries, incomplete = {}, false
    local favorites = Favorites("toys")
    for _, itemID in ipairs(ids) do
        if seen then seen[itemID] = true end
        local okT, _, toyName, icon = Call(T.GetToyInfo, itemID)
        if not okT then toyName, icon = nil, nil end
        if not toyName or toyName == "" then
            local itemName, _, _, _, _, _, _, _, _, itemIcon = GetItemInfo(itemID)
            toyName = itemName
            icon = icon or itemIcon
        end
        if toyName then
            entries[#entries + 1] = { kind = "toy", itemID = itemID, name = toyName,
                                      icon = icon, favorite = favorites[itemID] == true,
                                      canFavorite = true, favoriteList = "toys",
                                      favoriteKey = itemID, sortID = itemID }
        else
            incomplete = true   -- not cached yet; GET_ITEM_INFO_RECEIVED retries
        end
    end
    table.sort(entries, ByName)

    local info = { source = "Toy Box" }
    if okShown and shown == false then
        info.note = "Collected toys are hidden in the Toy Box; shown for the read"
    end
    return entries, info, incomplete
end

local toyInfo, toysIncomplete = {}, false

local function GetToys()
    if not cachedToys then
        cachedToys, toyInfo, toysIncomplete = ScanToys()
    end
    local toys = cachedToys
    -- Toy data can arrive after the first read at login. An empty answer is
    -- asked again next time rather than kept.
    if #toys == 0 then cachedToys = nil end
    return toys, toyInfo
end

-------------------------------
-- Companion pets
-------------------------------

local cachedPets, petInfo, petsIncomplete = nil, {}, false

function addon.InvalidatePets()
    cachedPets = nil
end

local COLLECTED_FILTER = _G.LE_PET_JOURNAL_FILTER_COLLECTED or 1

-- One entry per kind of pet: the journal's favorite copy first, then the
-- highest level.
local function KeepBest(bySpecies, pet)
    local key = pet.speciesID or pet.name
    local have = bySpecies[key]
    if not have
        or (pet.journalFavorite and not have.journalFavorite)
        or (pet.journalFavorite == have.journalFavorite and (pet.level or 0) > (have.level or 0)) then
        bySpecies[key] = pet
    end
end

local function JournalPets()
    local P = _G.C_PetJournal
    if type(P) ~= "table" then return nil end

    local bySpecies = {}
    local function Revoked(petID)
        local ok, revoked = Call(P.PetIsRevoked, petID)
        return ok and revoked == true
    end

    if type(P.GetOwnedPetIDs) == "function" and type(P.GetPetInfoByPetID) == "function" then
        local ok, ids = Call(P.GetOwnedPetIDs)
        if ok and type(ids) == "table" then
            for _, petID in ipairs(ids) do
                local okP, speciesID, customName, level, _, _, _, favorite, name, icon =
                    Call(P.GetPetInfoByPetID, petID)
                if okP and (customName or name) and not Revoked(petID) then
                    KeepBest(bySpecies, { petID = petID, speciesID = speciesID,
                        name = (customName and customName ~= "") and customName or name,
                        icon = icon, level = level, journalFavorite = favorite == true })
                end
            end
            return bySpecies, "Pet Journal"
        end
    end

    if type(P.GetNumPets) ~= "function" or type(P.GetPetInfoByIndex) ~= "function" then
        return nil
    end

    -- The indexed read only sees what the journal's filters show.
    local flipped = false
    local okC, checked = Call(P.IsFilterChecked, COLLECTED_FILTER)
    if okC and checked == false and type(P.SetFilterChecked) == "function" then
        quietUntil.pets = Now() + 1
        flipped = Call(P.SetFilterChecked, COLLECTED_FILTER, true)
    end

    local okN, count = Call(P.GetNumPets)
    if okN and type(count) == "number" then
        for index = 1, count do
            local okP, petID, speciesID, owned, customName, level, favorite, isRevoked,
                  speciesName, icon = Call(P.GetPetInfoByIndex, index)
            if okP and petID and owned and not isRevoked then
                KeepBest(bySpecies, { petID = petID, speciesID = speciesID,
                    name = (customName and customName ~= "") and customName or speciesName,
                    icon = icon, level = level, journalFavorite = favorite == true })
            end
        end
    end

    if flipped then
        quietUntil.pets = Now() + 1
        Call(P.SetFilterChecked, COLLECTED_FILTER, false)
    end
    return bySpecies, "Pet Journal (filtered list)"
end

-- The older companion list, for a client without a journal.
local function CompanionPets()
    local ok, count = Call(_G.GetNumCompanions, "CRITTER")
    if not ok or type(count) ~= "number" then return nil end
    local bySpecies = {}
    for index = 1, count do
        local okC, _, creatureName, creatureSpellID, icon = Call(_G.GetCompanionInfo, "CRITTER", index)
        if okC and creatureName and creatureSpellID then
            KeepBest(bySpecies, { kind = "companion", spellID = creatureSpellID,
                                  speciesID = creatureSpellID, name = creatureName, icon = icon })
        end
    end
    return bySpecies, "companions"
end

-- Pet items carried in the bags (class Miscellaneous, subclass Companion
-- Pets), for a client where using the item is how a pet is called -- or learned.
local function BagPets()
    if not GetItemInfoInstant or not GetContainerNumSlots or not GetContainerItemID then
        return nil
    end
    local bySpecies, incomplete = {}, false
    for bag = 0, 4 do
        local okS, slots = Call(GetContainerNumSlots, bag)
        for slot = 1, (okS and slots or 0) do
            local okI, itemID = Call(GetContainerItemID, bag, slot)
            if okI and itemID then
                local _, _, _, _, icon, classID, subclassID = GetItemInfoInstant(itemID)
                if classID == 15 and subclassID == 2 then
                    local name = GetItemInfo(itemID)
                    if name then
                        KeepBest(bySpecies, { kind = "item", itemID = itemID,
                                              speciesID = "item" .. itemID, name = name, icon = icon })
                    else
                        incomplete = true
                    end
                end
            end
        end
    end
    return bySpecies, "pet items in your bags", incomplete
end

local function ScanPets()
    local bySpecies, source = JournalPets()
    if not bySpecies or not next(bySpecies) then
        local companions, companionSource = CompanionPets()
        if companions and next(companions) then
            bySpecies, source = companions, companionSource
        end
    end
    local incomplete = false
    if not bySpecies or not next(bySpecies) then
        local carried, carriedSource, missing = BagPets()
        if carried and next(carried) then
            bySpecies, source = carried, carriedSource
        end
        incomplete = missing or false
    end

    local entries = {}
    local favorites = Favorites("pets")
    for _, pet in pairs(bySpecies or {}) do
        pet.kind = pet.kind or "pet"
        pet.favoriteKey = tostring(pet.speciesID or pet.name)
        pet.favoriteList = "pets"
        pet.canFavorite = true
        pet.favorite = favorites[pet.favoriteKey] == true
        pet.sortID = type(pet.speciesID) == "number" and pet.speciesID or 0
        entries[#entries + 1] = pet
    end
    table.sort(entries, ByName)

    local info = { source = source or "none" }
    if not source then
        info.note = "this client has no Pet Journal or companion list"
    end
    return entries, info, incomplete
end

local function GetPets()
    if not cachedPets then
        cachedPets, petInfo, petsIncomplete = ScanPets()
    end
    local pets = cachedPets
    if #pets == 0 then cachedPets = nil end   -- as for toys
    return pets, petInfo
end

-- Summoning from the journal is not a secure action, so the tray button calls
-- it from its click. Clicking the pet that is out puts it away.
function addon.SummonFlyoutPet(entry)
    if type(entry) ~= "table" then return end
    if entry.kind == "pet" and entry.petID then
        local P = _G.C_PetJournal
        if type(P) == "table" then Call(P.SummonPetByGUID, entry.petID) end
    elseif entry.kind == "companion" and entry.spellID then
        -- The list's order can move, so the pet is found again by its spell.
        local ok, count = Call(_G.GetNumCompanions, "CRITTER")
        for index = 1, (ok and count or 0) do
            local okC, _, _, spellID = Call(_G.GetCompanionInfo, "CRITTER", index)
            if okC and spellID == entry.spellID then
                Call(_G.CallCompanion, "CRITTER", index)
                return
            end
        end
    end
end

-- Middle-click in a tray: favorite or unfavorite, then put the tray in its new
-- order without closing it.
function addon.ToggleFlyoutFavorite(entry)
    if type(entry) ~= "table" or not entry.canFavorite or entry.favoriteKey == nil then return end
    local favorites = Favorites(entry.favoriteList)
    favorites[entry.favoriteKey] = (not favorites[entry.favoriteKey]) or nil

    local gridID, update
    if entry.favoriteList == "toys" then
        addon.InvalidateToys()
        gridID, update = addon.TOY_GRID_ID, "UpdateToyBar"
    else
        addon.InvalidatePets()
        gridID, update = addon.PET_GRID_ID, "UpdatePetBar"
    end
    if addon[update](addon) then addon:RequestUpdate() end

    local grid = addon:GetGrid(gridID)
    local item = grid and grid.items and grid.items[1]
    if item and item.flyout and addon.RedrawOpenFlyout then
        addon.RedrawOpenFlyout(item.flyout)
    end
end

-------------------------------
-- Profession windows
-------------------------------

-- Spells that open a profession window, every rank. Only the window openers:
-- the blacksmithing specialisations (Weaponsmith, Master Axesmith...) and the
-- gathering skills open nothing.
local CRAFT_WINDOWS = {
    { label = "Alchemy",        spells = { 2259, 3101, 3464, 11611 } },
    { label = "Blacksmithing",  spells = { 2018, 3100, 3538, 9785 }, profession = "blacksmithing" },
    { label = "Cooking",        spells = { 2550, 3102, 3413, 18260 } },
    { label = "Enchanting",     spells = { 7411, 7412, 7413, 13920 } },
    { label = "Engineering",    spells = { 4036, 4037, 4038, 12656 }, profession = "engineering" },
    { label = "First Aid",      spells = { 3273, 3274, 7924, 10846 } },
    { label = "Leatherworking", spells = { 2108, 3104, 3811, 10662 }, profession = "leatherworking" },
    { label = "Tailoring",      spells = { 3908, 3909, 3910, 12180 } },
    { label = "Smelting",       spells = { 2656 } },
    { label = "Poisons",        spells = { 2842 } },
}
addon.CRAFT_WINDOWS = CRAFT_WINDOWS

local BUILT_IN = {}
for _, window in ipairs(CRAFT_WINDOWS) do
    for _, spellID in ipairs(window.spells) do BUILT_IN[spellID] = true end
end

local function LearnedCraftSpells()
    local global = addon:GetGlobal()
    if not global then return {} end
    if type(global.craftWindowSpells) ~= "table" then global.craftWindowSpells = {} end
    return global.craftWindowSpells
end

local cachedCrafts

function addon.InvalidateCrafts()
    cachedCrafts = nil
end

local function ScanCrafts()
    local entries, byName = {}, {}
    local function Add(spellID, learned, profession)
        if not Known(spellID) then return end
        local name, _, icon = GetSpellInfo(spellID)
        if not name or byName[name] then return end
        -- A Weaponsmith's Blacksmithing shows the Weaponsmith icon (Crafting.lua).
        if profession and addon.ProfessionIcon then icon = addon.ProfessionIcon(profession, icon) end
        byName[name] = true
        entries[#entries + 1] = { kind = "spell", spellID = spellID, name = name,
                                  icon = icon, learned = learned, sortID = spellID }
    end
    for _, window in ipairs(CRAFT_WINDOWS) do
        -- Highest rank first; the name is the same for every rank.
        for i = #window.spells, 1, -1 do Add(window.spells[i], false, window.profession) end
    end
    local learned = {}
    for spellID in pairs(LearnedCraftSpells()) do learned[#learned + 1] = spellID end
    table.sort(learned)
    for _, spellID in ipairs(learned) do Add(spellID, true) end
    table.sort(entries, ByName)
    return entries, { source = "spells" }
end

local craftInfo = {}

local function GetCrafts()
    if not cachedCrafts then
        cachedCrafts, craftInfo = ScanCrafts()
    end
    return cachedCrafts, craftInfo
end

-- Pairing a cast with the professions window opening. Either can come first;
-- both have to land within a second of each other.
local PAIR_WINDOW = 1
local lastCast, lastShow

-- Never a window: repeating attacks fire a cast every swing or shot.
local NEVER_A_WINDOW = { [75] = true, [5019] = true, [6603] = true }   -- Auto Shot, Shoot, Attack

-- The name of the profession whose window is open, if the client says.
local function OpenProfessionName()
    local T = _G.C_TradeSkillUI
    if type(T) ~= "table" then return nil end
    for _, name in ipairs({ "GetChildProfessionInfo", "GetBaseProfessionInfo" }) do
        local ok, info = Call(T[name])
        if ok and type(info) == "table" and type(info.professionName) == "string"
            and info.professionName ~= "" then
            return info.professionName
        end
    end
    return nil
end

-- A window the built-in list already covers (Cooking, Smelting...) has nothing
-- to learn, whatever was cast just before it opened.
local function IsBuiltInWindow(professionName)
    if not professionName then return false end
    for _, window in ipairs(CRAFT_WINDOWS) do
        if window.label == professionName then return true end
        for _, spellID in ipairs(window.spells) do
            if GetSpellInfo(spellID) == professionName then return true end
        end
    end
    return false
end

local function ViewingSomeoneElses()
    local T = _G.C_TradeSkillUI
    if type(T) ~= "table" then return false end
    for _, name in ipairs({ "IsTradeSkillLinked", "IsTradeSkillGuild", "IsNPCCrafting" }) do
        local ok, yes = Call(T[name])
        if ok and yes then return true end
    end
    return false
end

-- Whether this spell is a recipe rather than the window itself: crafting
-- something straight after the window opens must not be taken for it.
local function IsRecipe(spellID)
    local T = _G.C_TradeSkillUI
    if type(T) ~= "table" then return false end
    local ok, info = Call(T.GetRecipeInfo, spellID)
    return ok and type(info) == "table"
end

local function IsPassive(spellID)
    local S = _G.C_Spell
    local ok, passive = Call(type(S) == "table" and S.IsSpellPassive, spellID)
    if ok then return passive == true end
    ok, passive = Call(_G.IsPassiveSpell, spellID)
    return ok and passive == true
end

-- Returns the spell it learned, or nil.
function addon.LearnCraftWindow(spellID)
    if type(spellID) ~= "number" or BUILT_IN[spellID] or NEVER_A_WINDOW[spellID] then
        return nil
    end
    if not Known(spellID) or IsPassive(spellID) or IsRecipe(spellID) then return nil end
    if not GetSpellInfo(spellID) then return nil end
    local learned = LearnedCraftSpells()
    if learned[spellID] then return nil end
    learned[spellID] = true
    addon.InvalidateCrafts()
    return spellID
end

local function TryPair()
    if not lastCast or not lastShow then return end
    if math.abs(lastShow.t - lastCast.t) > PAIR_WINDOW then return end
    local spellID, skip = lastCast.id, lastShow.skip
    lastCast, lastShow = nil, nil
    if skip then return end
    local learned = addon.LearnCraftWindow(spellID)
    if learned and addon.isReady then
        addon:Print("crafts bar: learned " .. (GetSpellInfo(learned) or learned) ..
                    " opens a profession window.")
        if addon:UpdateCraftWindowBar() then addon:RequestUpdate() end
    end
end

function addon.NoteCraftCast(spellID)
    if IsSecret(spellID) or type(spellID) ~= "number" then return end
    lastCast = { id = spellID, t = Now() }
    TryPair()
end

function addon.NoteCraftWindowShown()
    lastShow = { t = Now(),
                 skip = ViewingSomeoneElses() or IsBuiltInWindow(OpenProfessionName()) }
    TryPair()
end

function addon.ForgetCraftWindows()
    local global = addon:GetGlobal()
    local count = 0
    if global and type(global.craftWindowSpells) == "table" then
        for _ in pairs(global.craftWindowSpells) do count = count + 1 end
    end
    if global then global.craftWindowSpells = {} end
    addon.InvalidateCrafts()
    return count
end

-------------------------------
-- The bars
-------------------------------

local BARS = {
    { gridID = "TOY_GRID_ID", slotKey = addon.TOY_SLOT_KEY, title = "Toys", read = GetToys,
      method = "UpdateToyBar" },
    { gridID = "PET_GRID_ID", slotKey = addon.PET_SLOT_KEY, title = "Companion pets", read = GetPets,
      method = "UpdatePetBar" },
    { gridID = "CRAFTS_GRID_ID", slotKey = addon.CRAFTS_SLOT_KEY, title = "Crafts", read = GetCrafts,
      method = "UpdateCraftWindowBar" },
}

local signatures = {}

local function UpdateBar(self, bar)
    local gridID = self[bar.gridID]
    local grid = gridID and self:GetGrid(gridID)
    if not grid then return false end

    local items, selection = {}, { count = 0 }
    if grid.enabled then
        local entries, info = bar.read()
        selection.source = info and info.source
        selection.note = info and info.note
        selection.count = #entries
        selection.entries = entries
        if #entries > 0 then
            items[1] = {
                slotKey = bar.slotKey,
                flyout = entries,
                iconOverride = entries[1].icon,
                tooltipTitle = bar.title,
                -- The first entries (favorites) sit next to the button.
                nearestFirst = true,
                hideOnZero = false,
                showInCombat = false,
            }
        end
    end

    local wasEmpty = #(grid.items or {}) == 0
    grid.items = items
    self.flyoutSelection[gridID] = selection

    local signature = items[1] and Signature(items[1].flyout) or ""
    local changed = signature ~= signatures[gridID] or wasEmpty ~= (#items == 0)
    signatures[gridID] = signature
    return changed
end

for _, bar in ipairs(BARS) do
    addon[bar.method] = function(self) return UpdateBar(self, bar) end
end

-------------------------------
-- Events
-------------------------------

local driver = CreateFrame("Frame")
for _, event in ipairs({ "TOYS_UPDATED", "NEW_TOY_ADDED",
                         "PET_JOURNAL_LIST_UPDATE", "NEW_PET_ADDED", "PET_JOURNAL_PET_DELETED",
                         "COMPANION_LEARNED", "COMPANION_UNLEARNED",
                         "SPELLS_CHANGED", "TRADE_SKILL_SHOW", "UNIT_SPELLCAST_SUCCEEDED",
                         "GET_ITEM_INFO_RECEIVED", "BAG_UPDATE" }) do
    pcall(driver.RegisterEvent, driver, event)
end

-- Rescans waiting for item names, per list; reset when a list changes.
local MAX_RETRIES = 20
local retries = { toys = 0, pets = 0 }

-- Several journal events arrive together; one rebuild on the next frame.
local pending = {}
local function Schedule(method)
    if pending[method] then return end
    pending[method] = true
    local function Run()
        pending[method] = nil
        if not addon.isReady then return end
        local ok, changed = pcall(addon[method], addon)
        if ok and changed then addon:RequestUpdate() end
    end
    if C_Timer and C_Timer.After then C_Timer.After(0, Run) else Run() end
end

driver:SetScript("OnEvent", function(_, event, arg1, arg2, arg3)
    if event == "UNIT_SPELLCAST_SUCCEEDED" then
        if arg1 == "player" then addon.NoteCraftCast(arg3) end
        return
    elseif event == "TRADE_SKILL_SHOW" then
        addon.NoteCraftWindowShown()
        return
    end

    if event == "TOYS_UPDATED" or event == "NEW_TOY_ADDED" then
        if event == "TOYS_UPDATED" and Now() < quietUntil.toys then return end
        retries.toys = 0
        addon.InvalidateToys()
        Schedule("UpdateToyBar")
    elseif event == "PET_JOURNAL_LIST_UPDATE" or event == "NEW_PET_ADDED"
        or event == "PET_JOURNAL_PET_DELETED" or event == "COMPANION_LEARNED"
        or event == "COMPANION_UNLEARNED" then
        if event == "PET_JOURNAL_LIST_UPDATE" and Now() < quietUntil.pets then return end
        retries.pets = 0
        addon.InvalidatePets()
        Schedule("UpdatePetBar")
    elseif event == "SPELLS_CHANGED" then
        addon.InvalidateCrafts()
        Schedule("UpdateCraftWindowBar")
    elseif event == "GET_ITEM_INFO_RECEIVED" then
        -- A name that never arrives must not mean a rescan for every item the
        -- client ever looks up, so this gives up after a few tries.
        if toysIncomplete and retries.toys < MAX_RETRIES then
            retries.toys = retries.toys + 1
            addon.InvalidateToys()
            Schedule("UpdateToyBar")
        end
        if petsIncomplete and retries.pets < MAX_RETRIES then
            retries.pets = retries.pets + 1
            addon.InvalidatePets()
            Schedule("UpdatePetBar")
        end
    elseif event == "BAG_UPDATE" then
        -- Only matters when pets come from the bags.
        if petInfo and petInfo.source == "pet items in your bags" then
            addon.InvalidatePets()
            Schedule("UpdatePetBar")
        end
    end
end)

-------------------------------
-- /chair snack toys | pets | crafts
-------------------------------

function addon:FlyoutCommand(which, arg)
    if which == "crafts" and arg == "forget" then
        local count = self.ForgetCraftWindows()
        self:UpdateCraftWindowBar()
        self:RequestUpdate()
        self:Print("forgot " .. count .. " learned profession window" ..
                   (count == 1 and "" or "s") .. ".")
        return
    end

    local bar
    for _, candidate in ipairs(BARS) do
        if (which == "toys" and candidate.method == "UpdateToyBar")
            or (which == "pets" and candidate.method == "UpdatePetBar")
            or (which == "crafts" and candidate.method == "UpdateCraftWindowBar") then
            bar = candidate
        end
    end
    if not bar then return end

    if which == "toys" then self.InvalidateToys()
    elseif which == "pets" then self.InvalidatePets()
    else self.InvalidateCrafts() end

    local entries, info = bar.read()
    local grid = self:GetGrid(self[bar.gridID])
    print("|cffFFD100" .. bar.title .. "|r" ..
          ((grid and grid.enabled) and "" or " |cff808080(bar is off)|r") ..
          " |cff808080- " .. #entries .. " from " .. tostring(info and info.source or "none") .. "|r")
    if info and info.note then print("  |cffff9933" .. info.note .. "|r") end
    for _, entry in ipairs(entries) do
        local extra = ""
        if entry.learned then extra = " |cff808080(learned)|r" end
        if entry.favorite then extra = extra .. " |cffffd100*|r" end
        local id = entry.itemID or entry.spellID or entry.petID
        print("  " .. tostring(entry.name) .. " |cff808080(" .. tostring(id) .. ")|r" .. extra)
    end
    if which == "crafts" then
        print("  |cff808080A window not listed is learned the first time you open it. " ..
              "/chair snack crafts forget clears the learned ones.|r")
    end
    if grid and grid.enabled and self[bar.method](self) then self:RequestUpdate() end
end
