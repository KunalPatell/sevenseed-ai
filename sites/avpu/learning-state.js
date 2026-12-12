/* ============================================================================
   AVPU Three-Stage Learning State (want -> learning -> learned)
   Persisted in localStorage under avpu_learning_state_v1.
   Shared by progress-dashboard.html and courses.html so toggling on one page
   is reflected everywhere. Stage cycle: want -> learning -> learned -> want.
   ============================================================================ */
(function (root) {
  'use strict';

  var KEY = 'avpu_learning_state_v1';
  var STATES = ['want', 'learning', 'learned'];
  var LABELS = {
    want: 'Want to learn',
    learning: 'Learning',
    learned: 'Learned'
  };

  function load() {
    try {
      var raw = localStorage.getItem(KEY);
      return raw ? JSON.parse(raw) : {};
    } catch (e) {
      return {};
    }
  }

  function save(states) {
    try {
      localStorage.setItem(KEY, JSON.stringify(states));
    } catch (e) {
      /* private mode / quota - keep working in memory */
    }
  }

  function get(id) {
    return (load()[id] || 'want');
  }

  function set(id, state) {
    if (STATES.indexOf(state) === -1) return get(id);
    var states = load();
    states[id] = state;
    save(states);
    return state;
  }

  /* Advance one stage around the cycle and return the new stage. */
  function next(id) {
    var states = load();
    var cur = states[id] || 'want';
    var i = STATES.indexOf(cur);
    var nxt = STATES[(i + 1) % STATES.length];
    states[id] = nxt;
    save(states);
    return nxt;
  }

  function counts() {
    var states = load();
    var c = { want: 0, learning: 0, learned: 0 };
    Object.keys(states).forEach(function (id) {
      if (c[states[id]] !== undefined) c[states[id]] += 1;
    });
    return c;
  }

  root.AvpuLearningState = {
    KEY: KEY,
    STATES: STATES,
    LABELS: LABELS,
    load: load,
    save: save,
    get: get,
    set: set,
    next: next,
    counts: counts
  };
})(typeof window !== 'undefined' ? window : this);
