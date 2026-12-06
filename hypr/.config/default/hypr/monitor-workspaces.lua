-- Use native global IDs without Omarchy's monitor-block reconciliation. [D-GLOBAL-WORKSPACES]
local M = {}

function M.focus(n)
  return hl.dsp.focus({ workspace = tostring(n) })
end

function M.move_window(n, follow)
  return hl.dsp.window.move({ workspace = tostring(n), follow = follow })
end

function M.move_to_monitor(direction)
  return hl.dsp.workspace.move({ monitor = direction })
end

function M.move_window_to_monitor(direction)
  return hl.dsp.window.move({ monitor = direction })
end

-- Omarchy 4.6 monitor-settings keys display-panel choices by physical monitor.
-- Without a workspace state file, omarchy-hyprland-monitor-identity (which
-- saves them) falls back to the description, so match that here.
-- ponytail: two identical serial-less monitors share an identity; stock adds " #2".
function M.identities()
  local identities = {}
  for _, monitor in ipairs(hl.get_monitors()) do
    local description = monitor.description or ""
    identities[monitor.name] = description ~= "" and description or monitor.name
  end
  return identities
end

o.workspaces = M
return M
