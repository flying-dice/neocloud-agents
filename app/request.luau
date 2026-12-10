local http = require("neocloud:http")

local Request = {}
local headers = { ["cache-control"] = "no-store" }

function Request.failure(status, message)
    return http.response(status, { error = message }, headers)
end

function Request.json(status, payload)
    return http.response(status, payload, headers)
end

function Request.registry_write(req)
    -- Cross-origin forms cannot send this header, and the app does not accept CORS preflights.
    local site = req:header("sec-fetch-site")
    return req:header("x-agents-request") == "registry" and (not site or site == "same-origin")
end

function Request.body(req, max_bytes)
    if req:length() > max_bytes then
        return nil, Request.failure(413, "The request is too large.")
    end
    local ok, payload = pcall(req.json, req)
    if not ok or type(payload) ~= "userdata" then
        return nil, Request.failure(400, "Use a JSON object.")
    end
    return payload
end

return Request
