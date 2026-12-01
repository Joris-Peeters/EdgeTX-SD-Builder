-- blejoy.lua - start the ExpressLRS "BLE Joystick" mode from a Special Function.
--
-- Use: Special Function -> "Lua Script" -> blejoy (repeat: On).
--   SF active   -> ask the internal ELRS module to become a Bluetooth gamepad
--   SF inactive -> cancel BLE Joystick mode again
--
-- Based on https://gist.github.com/nurikk/f79df7b75a70ef6e573162a0fb0fa69d,
-- which hard-codes the parameter id ("23") of the BLE Joystick command. That id
-- differs between ELRS versions, so this version asks the module for its
-- parameter list and finds the command by name instead.
--
-- Tones: high beep = BLE Joystick started, low beep = command not found,
--        mid beep  = BLE Joystick cancelled.

local TX, ME = 0xEE, 0xEF          -- CRSF addresses: TX module, handset (as elrsV3.lua)
local PING, DEVINFO = 0x28, 0x29   -- device ping / device info
local PREAD, PENTRY = 0x2C, 0x2B   -- parameter read request / parameter entry
local PWRITE = 0x2D                -- parameter write
local T_COMMAND = 13               -- CRSF parameter type: COMMAND
local CLICK, CONFIRM, CANCEL = 1, 4, 5
local RUNNING, NEEDS_CONFIRM = 2, 3

-- idle -> ping -> scan -> start -> running   (or notfound)
local state = "idle"
local nFields, fieldId, bleId = 0, 1, nil
local nextTx, tries = 0, 0

local function cstr(data, i)       -- read a 0-terminated string at data[i]
  local s = ""
  while data[i] and data[i] ~= 0 do
    s = s .. string.char(data[i])
    i = i + 1
  end
  return s, i + 1
end

local function handle(cmd, data)
  if data[2] ~= TX then return end
  if cmd == DEVINFO and state == "ping" then
    -- name\0, serial(4), hw(4), sw(4), fieldCount(1), paramVersion(1)
    local _, i = cstr(data, 3)
    nFields = data[i + 12] or 0
    if nFields > 0 then
      state, fieldId, nextTx = "scan", 1, 0
    end
  elseif cmd == PENTRY then
    -- data[3]=id, [4]=chunks left, [5]=parent, [6]=type, [7..]=name\0, then type data
    local id = data[3]
    local ftype = data[6] and bit32.band(data[6], 0x7F)
    local name, i = cstr(data, 7)
    if state == "scan" and id == fieldId then
      if ftype == T_COMMAND and string.find(name, "Joystick", 1, true) then
        state, bleId, nextTx, tries = "start", id, 0, 0
      else
        fieldId, nextTx = fieldId + 1, 0
        if fieldId > nFields then
          state = "notfound"
          playTone(400, 400, 0)
        end
      end
    elseif state == "start" and id == bleId then
      local status = data[i]        -- COMMAND type data: status, timeout, info
      if status == NEEDS_CONFIRM then
        crossfireTelemetryPush(PWRITE, { TX, ME, bleId, CONFIRM })
      elseif status == RUNNING then
        state = "running"
        playTone(2000, 100, 0)
      end
    end
  end
end

local function run(event)
  if state == "idle" then
    state, nextTx = "ping", 0
  end

  local cmd, data = crossfireTelemetryPop()
  while cmd do
    handle(cmd, data)
    cmd, data = crossfireTelemetryPop()
  end

  local now = getTime()             -- 10 ms ticks
  if now < nextTx then return 0 end

  if state == "ping" then
    crossfireTelemetryPush(PING, { 0x00, 0xEA })
    nextTx = now + 100
  elseif state == "scan" then
    crossfireTelemetryPush(PREAD, { TX, ME, fieldId, 0 })
    nextTx = now + 50
  elseif state == "start" then
    tries = tries + 1
    if tries > 5 then               -- module never confirmed; rescan
      state, nextTx = "ping", now + 100
    else
      crossfireTelemetryPush(PWRITE, { TX, ME, bleId, CLICK })
      nextTx = now + 100
    end
  end
  return 0
end

local function background()
  if state == "running" or state == "start" then
    crossfireTelemetryPush(PWRITE, { TX, ME, bleId, CANCEL })
    playTone(1000, 100, 0)
  end
  state = "idle"
end

return { run = run, background = background }
