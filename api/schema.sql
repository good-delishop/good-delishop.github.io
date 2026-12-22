-- 조회수: 글(slug)마다 IP 암호화 값 1개당 1회만 집계
CREATE TABLE IF NOT EXISTS views (
  slug TEXT NOT NULL,
  iphash TEXT NOT NULL,
  created_at TEXT NOT NULL,
  PRIMARY KEY (slug, iphash)
);
-- 익명 댓글: 화면에는 IP 앞자리(ip_masked)만 표시, iphash는 도배 방지용(90일 뒤 비움)
CREATE TABLE IF NOT EXISTS comments (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  slug TEXT NOT NULL,
  nick TEXT NOT NULL,
  body TEXT NOT NULL,
  ip_masked TEXT NOT NULL,
  iphash TEXT NOT NULL,
  created_at TEXT NOT NULL,
  hidden INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_comments_slug ON comments(slug, hidden, id);
CREATE INDEX IF NOT EXISTS idx_comments_ip ON comments(iphash, created_at);
-- 공감 버튼: 글(slug)마다 IP 암호화 값 1개당 1개 (유익해요·흥미로워요·놀라워요·후속 원해요)
CREATE TABLE IF NOT EXISTS reactions (
  slug TEXT NOT NULL,
  iphash TEXT NOT NULL,
  type TEXT NOT NULL,
  created_at TEXT NOT NULL,
  PRIMARY KEY (slug, iphash)
);
-- 방문 기록(운영자 통계 전용, 90일 보관): 하루·페이지·방문자마다 1줄. src=유입 구분, ref=기타 사이트 이름
CREATE TABLE IF NOT EXISTS visits (
  day TEXT NOT NULL,
  path TEXT NOT NULL,
  iphash TEXT NOT NULL,
  src TEXT NOT NULL,
  ref TEXT NOT NULL DEFAULT '',
  device TEXT NOT NULL,
  created_at TEXT NOT NULL,
  PRIMARY KEY (day, path, iphash)
);
