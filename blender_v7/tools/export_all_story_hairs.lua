-- Fitted hair export for Blender (V7). Paste into Studio's Command Bar (Edit mode), or run via Studio MCP.
-- Every hair/hat ID used in AI-Vid stories (v6 + v7 history) + the free Roblox catalog hairs: 29 kept.
-- Removed 2026-11-28 by the owner after the fit test: curly_brown 9244010432 (lands off-head, invisible) and
-- bun_hair 17890789000 (oversized anime bun with a prop).
-- Each accessory is worn by a fresh R6 dummy (Roblox's own attachment snap = exact 1:1 fit), then everything
-- except the Head and the accessory Handle is deleted. Dummy i sits at x = 6*i (slot kept even if a load fails,
-- so blender_v7/tools/import_fitted_hairs.py can pair by position too).
-- Then: select Workspace.HairExportFitted > File > Export Selection > blender_v7/assets_cache/hair/hair_fitted.obj
-- Re-run safe: the old folder is replaced.

local HAIRS = {
	-- free Roblox catalog hairs
	{"spiky_blonde", 376524487},          -- Blonde Spiked Hair (Roblox)
	{"messy_brown", 63690008},            -- Pal Hair (Roblox)
	{"charmer_brown", 376548738},         -- Brown Charmer Hair (Roblox)
	{"true_blue", 451221329},             -- True Blue Hair (Roblox)
	{"girl_long", 376526888},             -- Straight Blonde Hair (Roblox)
	{"ponytail_black", 376527350},        -- Black Ponytail (Roblox)
	{"beanie_black", 1103003368},         -- Orange Beanie with Black Hair (Roblox)
	-- hairs used in past stories
	{"brown_hair_classic", 62234425},     -- Brown Hair (Roblox)
	{"beautiful_brown", 17877340},        -- Beautiful Brown Hair for Beautiful People (Roblox)
	{"brown_bun", 4903952621},            -- Brown Bun Hair
	{"y2k_ponytail_black", 10084548738},  -- Aesthetic Long Y2k Messy Ponytail (Black)
	{"blonde_b", 74528752688799},         -- Blonde Hair (Honey Hair)
	{"curly_hair_a", 71343213020367},     -- Curly Hair
	{"curly_hair_b", 84948868072722},     -- curly hair
	{"the_kid", 94946081980224},          -- The Kid Hair
	{"messy_fluffy_brown", 98588731108499}, -- Brown messy fluffy cool boy hair
	{"short_wavy_brown", 99108607984694}, -- Brown Short Wavy Male Hair v1
	{"ponytail_black_long", 100973074711029}, -- Black Ponytail (UGC)
	{"low_ponytail_brown", 121088051328294}, -- Cute Brown Low Ponytail
	{"curly_beach_black", 120646937583722}, -- Curly Messy Beach Hair Men Black
	{"side_part_black", 124340390453001}, -- Side Part Japanese Boy Men Formal Hair Black
	{"vintage_50s_brown", 129421843016867}, -- Vintage 50s Women's Brown Hair
	{"blonde_a", 138332213451880},        -- Blonde Hair (Hair Crew)
	{"mafia_side_part_black", 139671521768286}, -- Formal Men Mafia Side Part Curl Hair BLACK
	{"pigtails_black", 140124368601570},  -- kawaii cute moe baby pigtails black
	{"long_black", 140624854156017},      -- Long black hair
	-- hats used in past stories
	{"bucket_hat", 12400948539},          -- Bucket Hat
	{"sunhat", 14873143034},              -- Sunhat
	{"beanie_hat", 17500690164},          -- Beanie
}

local Players = game:GetService("Players")

local old = workspace:FindFirstChild("HairExportFitted")
if old then old:Destroy() end
local folder = Instance.new("Folder")
folder.Name = "HairExportFitted"
folder.Parent = workspace

-- Same weld AddAccessory makes: Handle attachment snapped onto the Head attachment of the same name.
local function manualAttach(char, acc)
	local handle = acc:FindFirstChild("Handle")
	local accAtt = handle and handle:FindFirstChildWhichIsA("Attachment")
	local headAtt = accAtt and char:FindFirstChild(accAtt.Name, true)
	if not headAtt then return false end
	acc.Parent = char
	handle.CFrame = headAtt.WorldCFrame * accAtt.CFrame:Inverse()
	local w = Instance.new("WeldConstraint")
	w.Part0, w.Part1, w.Parent = headAtt.Parent, handle, handle
	return true
end

local ok_n, report = 0, {}
for i, entry in ipairs(HAIRS) do
	local name, id = entry[1], entry[2]
	local x = (i - 1) * 6
	local ok, err = pcall(function()
		local acc
		for _, o in ipairs(game:GetObjects("rbxassetid://" .. id)) do
			acc = o:IsA("Accessory") and o or o:FindFirstChildWhichIsA("Accessory", true)
			if acc then break end
		end
		assert(acc, "no Accessory in asset")
		local dummy = Players:CreateHumanoidModelFromDescription(Instance.new("HumanoidDescription"), Enum.HumanoidRigType.R6)
		dummy:PivotTo(CFrame.new(x, 3, 0))
		dummy.Parent = folder
		local added = pcall(function() dummy.Humanoid:AddAccessory(acc) end)
		task.wait(0.15)
		if not (added and acc.Parent == dummy) then
			assert(manualAttach(dummy, acc), "could not attach")
		end
		local head = dummy:FindFirstChild("Head")
		head.Anchored = true
		local handle = acc:FindFirstChild("Handle")
		handle.Anchored = true
		for _, p in ipairs(dummy:GetDescendants()) do
			if p:IsA("BasePart") and p ~= head and p ~= handle then p:Destroy() end
		end
		dummy.Name = name
		head.Name = name .. "_RefHead"
		handle.Name = name .. "_Hair"
	end)
	if ok then ok_n += 1 else table.insert(report, name .. " (" .. id .. "): " .. tostring(err)) end
end
print(("HairExportFitted: %d/%d attached"):format(ok_n, #HAIRS))
for _, line in ipairs(report) do warn("FAILED " .. line) end
