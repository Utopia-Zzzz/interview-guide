-- 滑动窗口限流 Lua 脚本
-- 与 Java @RateLimit 注解行为一致
-- KEYS[1]: ratelimit:{module:function}:dimension
-- ARGV[1]: window_size_seconds
-- ARGV[2]: max_requests

local key = KEYS[1]
local window = tonumber(ARGV[1])
local max_requests = tonumber(ARGV[2])
local now = redis.call('TIME')
local current_time = tonumber(now[1]) * 1000 + math.floor(tonumber(now[2]) / 1000)
local window_start = current_time - window * 1000

redis.call('ZREMRANGEBYSCORE', key, 0, window_start)
local count = redis.call('ZCARD', key)

if count < max_requests then
    redis.call('ZADD', key, current_time, current_time .. '-' .. count)
    redis.call('EXPIRE', key, window * 2)
    return 1
else
    return 0
end
