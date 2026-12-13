const path = require('path');
try {
  require('dotenv').config({ path: path.join(__dirname, '..', '.env') });
} catch (_) {
  // dotenv optional before npm install
}

const ROOT_DIR = path.join(__dirname, '..');

module.exports = {
  rootDir: ROOT_DIR,
  port: parseInt(process.env.PORT || '3000', 10),
  sessionSecret: process.env.SESSION_SECRET || 'mrsfera-dev-secret-change-in-production',
  dataDir: path.join(ROOT_DIR, 'data'),
  uploadsDir: path.join(ROOT_DIR, 'uploads'),
  samplesDir: path.join(ROOT_DIR, 'samples'),
  dbPath: process.env.DB_PATH || path.join(ROOT_DIR, 'data', 'mrsfera.sqlite'),

  ai: {
    provider: (process.env.AI_PROVIDER || 'auto').toLowerCase(),
    gigachat: {
      authKey: process.env.GIGACHAT_AUTH_KEY || '',
      scope: process.env.GIGACHAT_SCOPE || 'GIGACHAT_API_PERS',
      model: process.env.GIGACHAT_MODEL || 'GigaChat-2-Pro',
      insecureTls: process.env.GIGACHAT_INSECURE_TLS === 'true',
      oauthUrl: 'https://ngw.devices.sberbank.ru:9443/api/v2/oauth',
      apiBaseUrl: 'https://gigachat.devices.sberbank.ru/api/v1'
    },
    openai: {
      apiKey: process.env.OPENAI_API_KEY || '',
      baseUrl: (process.env.OPENAI_BASE_URL || 'https://api.openai.com/v1').replace(/\/+$/, ''),
      model: process.env.OPENAI_MODEL || 'gpt-4o-mini'
    },
    ollama: {
      baseUrl: (process.env.OLLAMA_BASE_URL || 'http://127.0.0.1:11434').replace(/\/+$/, ''),
      model: process.env.OLLAMA_MODEL || 'qwen2.5vl:7b'
    }
  },

  security: {
    rateLimitPerHour: parseInt(process.env.LLM_RATE_LIMIT_PER_HOUR || '20', 10),
    rateLimitPerDay: parseInt(process.env.LLM_RATE_LIMIT_PER_DAY || '60', 10),
    privacyMaskPiiDefault: process.env.PRIVACY_MASK_PII_DEFAULT !== 'false',
    shareLinkTtlHours: parseInt(process.env.SHARE_LINK_TTL_HOURS || '48', 10),
    maxUploadSizeBytes: 15 * 1024 * 1024 // 15 MB
  }
};
