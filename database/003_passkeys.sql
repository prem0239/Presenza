CREATE TABLE passkeys (
 id TEXT PRIMARY KEY, person TEXT NOT NULL REFERENCES people, name TEXT NOT NULL,
 credential TEXT NOT NULL UNIQUE, public_key TEXT NOT NULL, counter BIGINT NOT NULL,
 created BIGINT NOT NULL, last_used BIGINT
);
CREATE INDEX passkeys_person ON passkeys(person);
CREATE TABLE passkey_prompts (
 digest TEXT PRIMARY KEY, challenge TEXT NOT NULL, purpose TEXT NOT NULL,
 binding TEXT NOT NULL, expires BIGINT NOT NULL
);
CREATE INDEX passkey_expiry ON passkey_prompts(expires);
