const config = require('../config');
const { getDb, logAudit } = require('../db');

function getRateLimitStatus(userId) {
  const db = getDb();
  const now = Date.now();
  const hourAgo = new Date(now - 60 * 60 * 1000).toISOString();
  const dayAgo = new Date(now - 24 * 60 * 60 * 1000).toISOString();

  const hourRow = db.prepare(
    'SELECT COUNT(*) as cnt FROM llm_usage WHERE user_id = ? AND created_at >= ?'
  ).get(userId, hourAgo);

  const dayRow = db.prepare(
    'SELECT COUNT(*) as cnt FROM llm_usage WHERE user_id = ? AND created_at >= ?'
  ).get(userId, dayAgo);

  const usedHour = Number(hourRow ? hourRow.cnt : 0);
  const usedDay = Number(dayRow ? dayRow.cnt : 0);
  const limitHour = config.security.rateLimitPerHour;
  const limitDay = config.security.rateLimitPerDay;

  return {
    usedHour,
    limitHour,
    remainingHour: Math.max(0, limitHour - usedHour),
    usedDay,
    limitDay,
    remainingDay: Math.max(0, limitDay - usedDay),
    allowed: usedHour < limitHour && usedDay < limitDay
  };
}

function recordLlmUsage(userId, { provider, model, action, tokensEstimate = 0, latencyMs = 0 }) {
  const db = getDb();
  db.prepare(`
    INSERT INTO llm_usage (user_id, provider, model, action, tokens_estimate, latency_ms, created_at)
    VALUES (?, ?, ?, ?, ?, ?, ?)
  `).run(userId, provider, model, action, tokensEstimate, latencyMs, new Date().toISOString());
}

function enforceLlmRateLimit(req, res, next) {
  if (!req.user) {
    return res.status(401).json({ error: 'Требуется авторизация' });
  }
  const status = getRateLimitStatus(req.user.id);
  res.setHeader('X-RateLimit-Limit-Hour', String(status.limitHour));
  res.setHeader('X-RateLimit-Remaining-Hour', String(status.remainingHour));
  res.setHeader('X-RateLimit-Limit-Day', String(status.limitDay));
  res.setHeader('X-RateLimit-Remaining-Day', String(status.remainingDay));

  if (!status.allowed) {
    logAudit(req.user.id, 'llm_rate_limit_exceeded', status);
    return res.status(429).json({
      error: 'Превышен лимит запросов к ИИ. Попробуйте позже или отредактируйте распознанные данные вручную.',
      code: 'RATE_LIMIT_EXCEEDED',
      rateLimit: status
    });
  }

  req.rateLimitStatus = status;
  next();
}

module.exports = {
  getRateLimitStatus,
  recordLlmUsage,
  enforceLlmRateLimit
};
