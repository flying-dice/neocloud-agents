-- The app routes sit outside NeoCloud's control API authentication.
-- Store only the SHA-256 digest of a random application bearer, never the bearer itself.
local env = require("neocloud:env")
local hash = require("@neoc/hash")
local hex = require("@neoc/hex")
local hmac = require("@neoc/hmac")
local http = require("neocloud:http")

local Auth = {}
local headers = { ["cache-control"] = "no-store" }

function Auth.failure(status, message)
    return http.response(status, { error = message }, headers)
end

function Auth.json(status, payload)
    return http.response(status, payload, headers)
end

function Auth.check(req)
    if env.get("FLEET_ACCESS_MODE") == "private-tailnet" then
        local site = req:header("sec-fetch-site")
        if site and site ~= "" and site ~= "same-origin" and site ~= "none" then
            return false, Auth.failure(403, "Open Agents on this node.")
        end
        if req.method ~= "GET" and req.method ~= "HEAD" then
            local origin = env.get("FLEET_APP_ORIGIN")
            if not origin or origin == "" or req:header("origin") ~= origin then
                return false, Auth.failure(403, "Open Agents on this node to change a registration.")
            end
        end
        return true
    end
    local digest = env.get("ADMIN_TOKEN_SHA256")
    if type(digest) ~= "string" or #digest ~= 64 or not digest:match("^%x+$") then
        return false, Auth.failure(503, "This deployment is waiting for the operator to configure access.")
    end
    local header = req:header("authorization") or ""
    local token = header:match("^Bearer (%x+)$")
    if not token or #token ~= 64 or not hmac.verify(hex.encode(hash.hash("sha256", token)), digest:lower()) then
        return false, Auth.failure(401, "Enter the application access code.")
    end
    return true
end

function Auth.body(req, max_bytes)
    if req:length() > max_bytes then
        return nil, Auth.failure(413, "The request is too large.")
    end
    local ok, payload = pcall(req.json, req)
    if not ok or type(payload) ~= "userdata" then
        return nil, Auth.failure(400, "Use a JSON object.")
    end
    return payload
end

return Auth
