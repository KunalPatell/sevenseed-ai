/* ============================================================================
   AVPU Unified Learner Store (avpu/learner-store.js)
   Single localStorage-backed profile aggregating XP, consecutive-day streaks,
   30-day activity heatmap, unlockable achievement badges, and cross-module
   progress across DAG Graph, SM-2 Review Queue, Code Lab, Duo League,
   100-Day Challenge, Varsity Modules, and Hake Learning Outcomes.
   100% client-side, zero telemetry, full JSON export/import portability.
   ============================================================================ */
(function (root) {
  'use strict';

  var PROFILE_KEY = 'avpu_learner_profile_v1';

  var LEAGUE_TIERS = [
    { name: 'Bronze', minXp: 0, color: '#cd7f32', icon: '🥉' },
    { name: 'Silver', minXp: 150, color: '#cbd5e1', icon: '🥈' },
    { name: 'Gold', minXp: 400, color: '#fbbf24', icon: '🥇' },
    { name: 'Sapphire', minXp: 800, color: '#38bdf8', icon: '💎' },
    { name: 'Diamond', minXp: 1400, color: '#a855f7', icon: '💠' },
    { name: 'Obsidian', minXp: 2500, color: '#10b981', icon: '👑' }
  ];

  function todayIso() {
    var d = new Date();
    var m = String(d.getMonth() + 1).padStart(2, '0');
    var day = String(d.getDate()).padStart(2, '0');
    return d.getFullYear() + '-' + m + '-' + day;
  }

  function isoDaysDiff(a, b) {
    if (!a || !b) return 999;
    var da = new Date(a + 'T00:00:00Z');
    var db = new Date(b + 'T00:00:00Z');
    return Math.round((db - da) / 86400000);
  }

  function safeParse(key, fallback) {
    try {
      var raw = localStorage.getItem(key);
      return raw ? JSON.parse(raw) : fallback;
    } catch (_) {
      return fallback;
    }
  }

  function defaultProfile() {
    return {
      xp: 0,
      streak: 0,
      bestStreak: 0,
      lastActiveDay: null,
      dailyCounts: {},
      quizCorrect: 0,
      quizAttempted: 0,
      freezeCount: 0,
      events: []
    };
  }

  function loadProfile() {
    var p = safeParse(PROFILE_KEY, null);
    if (!p || typeof p !== 'object') return defaultProfile();
    var d = defaultProfile();
    return {
      xp: Number(p.xp) || 0,
      streak: Number(p.streak) || 0,
      bestStreak: Number(p.bestStreak) || 0,
      lastActiveDay: p.lastActiveDay || null,
      dailyCounts: (p.dailyCounts && typeof p.dailyCounts === 'object') ? p.dailyCounts : {},
      quizCorrect: Number(p.quizCorrect) || 0,
      quizAttempted: Number(p.quizAttempted) || 0,
      freezeCount: Math.min(MAX_FREEZES, Math.max(0, Number(p.freezeCount) || 0)),
      events: Array.isArray(p.events) ? p.events : []
    };
  }

  function saveProfile(p) {
    try {
      localStorage.setItem(PROFILE_KEY, JSON.stringify(p));
    } catch (_) {}
  }

  // A streak freeze covers exactly one missed day. You earn one for every
  // 7 days in a row (at most MAX_FREEZES saved). It is used up only when you
  // study again after missing a single day; reading stats never spends it.
  var MAX_FREEZES = 2;

  function computeEffectiveStreak(p) {
    if (!p.lastActiveDay) return 0;
    var gap = isoDaysDiff(p.lastActiveDay, todayIso());
    if (gap === 0 || gap === 1) return p.streak;
    if (gap === 2 && p.freezeCount > 0) return p.streak;
    return 0;
  }

  function showXpToast(msg) {
    if (typeof document === 'undefined' || !document.body) return;
    var el = document.getElementById('avpuXpToast');
    if (!el) {
      el = document.createElement('div');
      el.id = 'avpuXpToast';
      el.style.cssText = [
        'position:fixed', 'bottom:22px', 'right:22px', 'z-index:9999',
        'padding:11px 16px', 'border-radius:12px',
        'background:rgba(15,23,42,0.95)', 'border:1px solid rgba(56,189,248,0.45)',
        'color:#e2e8f0', 'font-size:13px', 'font-weight:700',
        'box-shadow:0 12px 32px rgba(0,0,0,0.45)', 'backdrop-filter:blur(10px)',
        'transition:opacity 0.25s, transform 0.25s', 'opacity:0', 'transform:translateY(10px)'
      ].join(';');
      document.body.appendChild(el);
    }
    el.textContent = msg;
    el.style.opacity = '1';
    el.style.transform = 'translateY(0)';
    clearTimeout(el._tid);
    el._tid = setTimeout(function () {
      el.style.opacity = '0';
      el.style.transform = 'translateY(10px)';
    }, 2600);
  }

  function recordEvent(kind, xpDelta, label, meta) {
    var p = loadProfile();
    var today = todayIso();
    var xp = Math.max(0, Number(xpDelta) || 0);
    var freezeNote = '';
    p.xp += xp;

    if (p.lastActiveDay !== today) {
      var gap = p.lastActiveDay ? isoDaysDiff(p.lastActiveDay, today) : 999;
      if (gap === 1) {
        p.streak += 1;
      } else if (gap === 2 && p.freezeCount > 0) {
        p.freezeCount -= 1;
        p.streak += 1;
        freezeNote = 'Streak freeze used: yesterday was covered, your streak continues';
      } else {
        p.streak = 1;
      }
      if (p.streak > p.bestStreak) p.bestStreak = p.streak;
      p.lastActiveDay = today;
      if (p.streak % 7 === 0 && p.freezeCount < MAX_FREEZES) {
        p.freezeCount += 1;
        freezeNote = 'Streak freeze earned for 7 days in a row: it covers one missed day';
      }
    }

    p.dailyCounts[today] = (Number(p.dailyCounts[today]) || 0) + 1;

    if (kind === 'quiz_correct') {
      p.quizCorrect += 1;
      p.quizAttempted += 1;
    } else if (kind === 'quiz_wrong') {
      p.quizAttempted += 1;
    }

    p.events.unshift({
      kind: String(kind || 'study'),
      xp: xp,
      label: String(label || 'Study activity'),
      at: new Date().toISOString(),
      meta: meta || null
    });
    p.events = p.events.slice(0, 60);
    saveProfile(p);

    if (xp > 0) {
      showXpToast('+' + xp + ' XP · ' + label);
    }
    if (freezeNote) {
      setTimeout(function () { showXpToast('\u2744\ufe0f ' + freezeNote); }, xp > 0 ? 2900 : 0);
    }
    return getStats();
  }

  function leagueForXp(xp) {
    var current = LEAGUE_TIERS[0];
    var next = LEAGUE_TIERS[1] || null;
    for (var i = 0; i < LEAGUE_TIERS.length; i++) {
      if (xp >= LEAGUE_TIERS[i].minXp) {
        current = LEAGUE_TIERS[i];
        next = LEAGUE_TIERS[i + 1] || null;
      }
    }
    var pct = 100;
    if (next) {
      var span = Math.max(1, next.minXp - current.minXp);
      pct = Math.min(100, Math.round(((xp - current.minXp) / span) * 100));
    }
    return { current: current, next: next, progressPct: pct, tiers: LEAGUE_TIERS };
  }

  function getStats() {
    var p = loadProfile();
    var dagMastered = safeParse('avpu_mastered_dag', []);
    var dagCount = Array.isArray(dagMastered) ? dagMastered.length : 0;

    var srs = safeParse('avpu_srs_state_v1', { cards: {}, history: [], streak: 0, customCards: [] });
    var srsHistory = Array.isArray(srs.history) ? srs.history : [];
    var srsPassed = srsHistory.filter(function (h) { return Number(h.q) >= 3; }).length;
    var srsRetention = srsHistory.length ? Math.round((srsPassed / srsHistory.length) * 100) : null;
    var srsCards = (srs.cards && typeof srs.cards === 'object') ? srs.cards : {};
    var srsMature = Object.values(srsCards).filter(function (c) { return (Number(c.interval) || 0) >= 21; }).length;
    var today = todayIso();
    var srsDue = Object.values(srsCards).filter(function (c) { return !c.due || c.due <= today; }).length;
    var srsCustomCount = Array.isArray(srs.customCards) ? srs.customCards.length : 0;

    var codeLabPassed = safeParse('avpu_code_lab_passed_v1', []);
    var codeLabList = Array.isArray(codeLabPassed) ? codeLabPassed : [];

    var days100 = safeParse('avpu_100days_done', []);
    var days100Count = Array.isArray(days100) ? days100.length : 0;

    var varsityDone = safeParse('avpu_varsity_done', []);
    var varsityCount = Array.isArray(varsityDone) ? varsityDone.length : 0;

    var outcomes = safeParse('avpu_learning_outcomes_v1', []);
    var hakeAvg = null;
    if (Array.isArray(outcomes) && outcomes.length) {
      var sumG = 0;
      outcomes.forEach(function (o) {
        var pre = Math.min(99, Math.max(0, Number(o.pre) || 0));
        var post = Math.min(100, Math.max(0, Number(o.post) || 0));
        sumG += (100 - pre) > 0 ? (post - pre) / (100 - pre) : 0;
      });
      hakeAvg = Number((sumG / outcomes.length).toFixed(2));
    }

    // Backfill derived baseline XP if user mastered things before learner-store existed
    var derivedFloorXp = (dagCount * 50) + (codeLabList.length * 100) + (srsHistory.length * 10);
    var totalXp = Math.max(p.xp, derivedFloorXp);
    var activeStreak = Math.max(computeEffectiveStreak(p), Number(srs.streak) || 0);
    var quizAcc = p.quizAttempted > 0 ? Math.round((p.quizCorrect / p.quizAttempted) * 100) : null;
    var league = leagueForXp(totalXp);

    var badges = [
      { id: 'first_dag', icon: '🧭', title: 'Graph Explorer', desc: 'Master your first Knowledge DAG concept', current: dagCount, target: 1, unlocked: dagCount >= 1 },
      { id: 'dag_architect', icon: '🧠', title: 'DAG Architect', desc: 'Master 5+ AI Engineering DAG concepts', current: dagCount, target: 5, unlocked: dagCount >= 5 },
      { id: 'srs_initiate', icon: '🔁', title: 'Memory Apprentice', desc: 'Grade 5 spaced repetition reviews', current: srsHistory.length, target: 5, unlocked: srsHistory.length >= 5 },
      { id: 'srs_master', icon: '📚', title: 'Long-Term Retention', desc: 'Grade 25 SM-2 reviews or mature 3 cards', current: srsHistory.length, target: 25, unlocked: srsHistory.length >= 25 || srsMature >= 3 },
      { id: 'code_verified', icon: '💻', title: 'Verified Kernel Author', desc: 'Pass real Python assertions on a Code Lab', current: codeLabList.length, target: 1, unlocked: codeLabList.length >= 1 },
      { id: 'code_polymath', icon: '⚡', title: 'AI Systems Builder', desc: 'Pass 4+ Python Code Lab suites', current: codeLabList.length, target: 4, unlocked: codeLabList.length >= 4 },
      { id: 'streak_3', icon: '🔥', title: 'Consistency Spark', desc: 'Reach a 3-day active study streak', current: activeStreak, target: 3, unlocked: activeStreak >= 3 },
      { id: 'quiz_ace', icon: '🎯', title: 'Arena Tactician', desc: 'Answer 5 Duo League challenges correctly', current: p.quizCorrect, target: 5, unlocked: p.quizCorrect >= 5 },
      { id: 'xp_gold', icon: '🥇', title: 'Gold League Scholar', desc: 'Accumulate 400+ unified XP', current: totalXp, target: 400, unlocked: totalXp >= 400 }
    ];

    return {
      xp: totalXp,
      streak: activeStreak,
      bestStreak: Math.max(p.bestStreak, activeStreak),
      freezeCount: p.freezeCount,
      lastActiveDay: p.lastActiveDay,
      dailyCounts: p.dailyCounts,
      events: p.events,
      league: league,
      dag: { masteredIds: dagMastered, count: dagCount },
      srs: { reviews: srsHistory.length, retentionPct: srsRetention, mature: srsMature, dueTracked: srsDue, customCards: srsCustomCount },
      codeLab: { passedIds: codeLabList, count: codeLabList.length, total: 6 },
      quiz: { correct: p.quizCorrect, attempted: p.quizAttempted, accuracyPct: quizAcc },
      challenge100: { count: days100Count },
      varsity: { count: varsityCount },
      outcomes: { hakeAvg: hakeAvg, entries: Array.isArray(outcomes) ? outcomes.length : 0 },
      badges: badges,
      unlockedBadgesCount: badges.filter(function (b) { return b.unlocked; }).length
    };
  }

  function exportSnapshot() {
    var keys = [
      PROFILE_KEY, 'avpu_mastered_dag', 'avpu_srs_state_v1',
      'avpu_code_lab_passed_v1', 'avpu_100days_done', 'avpu_varsity_done',
      'avpu_curriculum_mastered', 'avpu_learning_outcomes_v1'
    ];
    var dump = { exportedAt: new Date().toISOString(), version: 1, data: {} };
    keys.forEach(function (k) {
      var val = localStorage.getItem(k);
      if (val !== null) dump.data[k] = val;
    });
    return dump;
  }

  function importSnapshot(obj) {
    if (!obj || typeof obj !== 'object' || !obj.data || typeof obj.data !== 'object') {
      throw new Error('Invalid AVPU backup JSON format.');
    }
    var allowed = [
      PROFILE_KEY, 'avpu_mastered_dag', 'avpu_srs_state_v1',
      'avpu_code_lab_passed_v1', 'avpu_100days_done', 'avpu_varsity_done',
      'avpu_curriculum_mastered', 'avpu_learning_outcomes_v1'
    ];
    var restored = 0;
    allowed.forEach(function (k) {
      if (typeof obj.data[k] === 'string') {
        localStorage.setItem(k, obj.data[k]);
        restored++;
      }
    });
    return restored;
  }

  root.AvpuLearner = {
    PROFILE_KEY: PROFILE_KEY,
    LEAGUE_TIERS: LEAGUE_TIERS,
    todayIso: todayIso,
    loadProfile: loadProfile,
    recordEvent: recordEvent,
    getStats: getStats,
    exportSnapshot: exportSnapshot,
    importSnapshot: importSnapshot,
    showXpToast: showXpToast
  };
})(typeof window !== 'undefined' ? window : this);

