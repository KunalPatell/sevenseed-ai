# Sevenseed Design System

Shared design tokens, components, animation classes, and UX laws inherited by all Nine venture sites.

Location: `sites/style.css` (tokens + components), `sites/app.js` (behaviour), `sites/index.html` (hub page + GSAP CDN).

## 1. Color tokens

Defined in `:root` (dark default) and overridden in `:root[data-theme="light"]`.

| Token | Dark | Light | Purpose |
|---|---|---|---|
| `--bg` | `#060609` | `#f5f6fb` | Page background |
| `--bg-1` | `#0d0d16` | `#ffffff` | Surface / card bg |
| `--bg-2` | `#12121e` | `#f0f1f8` | Elevated surface |
| `--bg-3` | `#18182a` | `#e7e9f3` | Subtle surface |
| `--border` | `rgba(255,255,255,.07)` | `rgba(20,20,45,.09)` | Hairline borders |
| `--border-hi` | `rgba(255,255,255,.14)` | `rgba(20,20,45,.16)` | Stronger borders |
| `--text` | `#eeeef8` | `#13131f` | Primary text |
| `--text-2` | `#9aa0b8` | `#4c4f68` | Secondary text |
| `--text-3` | `#5b5f78` | `#7d7f9a` | Muted text |
| `--primary` | `#6366f1` | (same) | Brand / CTAs |
| `--primary-l` | `#a5b4fc` | (same) | Light primary tint |
| `--secondary` | `#a855f7` | (same) | Accent |
| `--secondary-l` | `#d8b4fe` | (same) | Light secondary tint |
| `--primary-rgb` | `99,102,241` | (same) | For `rgba()` usage |
| `--secondary-rgb` | `168,85,247` | (same) | For `rgba()` usage |

Glass surface tokens: `--glass-a` / `--glass-b` / `--glass-c` / `--glass-d` (theme-aware translucent fills).

## 2. Spacing, radius, shadow

| Token | Value | Purpose |
|---|---|---|
| `--radius` | `16px` | Standard border radius |
| `--radius-sm` | `10px` | Tight radius (buttons, chips) |
| `--shadow` | `0 10px 40px rgba(0,0,0,.45)` | Card shadow |
| `--shadow-lg` | `0 24px 70px rgba(0,0,0,.6)` | Deep shadow |
| `--maxw` | `1320px` | Content max width |
| `--nav-h` | `66px` | Nav height (scroll padding) |
| `--t` | `.25s ease` | Standard transition |

## 3. Component classes

### Buttons
- `.btn` — base button (inline-flex, rounded, transition)
- `.btn.lg` — large padding variant
- `.btn-primary` — gradient primary with glow shadow
- `.btn-ghost` — glass surface, subtle border
- `.btn-magnetic` — follows cursor slightly on hover (JS-driven)

### Cards
- `.card` — venture / info card with `--c` accent color hook
- `.card-3d` / `.card-3d-inner` — perspective + preserve-3d for tilt effect

### Glass surfaces
- `.glass` — `var(--glass-a)` fill, `blur(12px)`, `--border-hi` border, `--radius`
- `.glass-sm` — `var(--glass-b)` fill, `blur(8px)`, `--border` border, `--radius-sm`

### Section headers
- `.section-kicker` — uppercase pill label with primary tint
- `.section-header` — flex row, space-between, wraps, gap 16px

### Toasts / reveals
- `.toast-stack`, `.ss-toast-*` — toast notifications (see style.css)
- `.reveal`, `.reveal.in` — legacy reveal class
- `.reveal-up`, `.reveal-up.in` — slide-up scroll reveal
- `.reveal-fade`, `.reveal-fade.in` — fade-in scroll reveal
- `.stagger-child > *`, `.stagger-child.in > *` — staggered child reveal

## 4. Animation classes

| Class | Behaviour |
|---|---|
| `.reveal-up` | Starts `opacity:0; translateY(30px)`, animates to `in` state over 0.7s |
| `.reveal-fade` | Starts `opacity:0`, animates to `in` over 0.6s |
| `.stagger-child > *` | Each child fades/slides up with 0.1s stagger |
| `.btn-magnetic` | Button drifts toward cursor on hover (GSAP) |
| `.float` | Gentle vertical float (4s infinite) |
| `.shimmer` | Animated gradient shimmer (2.4s infinite) |

All scroll reveals use GSAP ScrollTrigger with `start: 'top 85%'` and `toggleActions: 'play none none none'`. `prefers-reduced-motion: reduce` disables transitions/animations and forces `opacity:1`.

Motion hygiene: max 3–4 animation types per page; scrub timelines use `ease:'none'`; respects reduced motion.

## 5. UX laws applied

Guidelines from lawsofux.com applied across venture sites:

- **Hick's Law** — limit choices; venture hub shows 8 ventures max; navigation grouped into logical clusters.
- **Miller's Law** — chunk info into ~7±1 items; cards keep bullet lists short (3 items max).
- **Fitts's Law** — primary CTAs are large, touch-friendly (`--radius-sm`, min 44px tap targets), placed where reachable.
- **Doherty Threshold** — system responds under 400ms; preloader and instant reveals keep perceived performance high.
- **Zeigarnik Effect** — progress indicators and incomplete-task states encourage completion (scheduled work, pending repairs).
- **Peak-End Rule** — strong hero + confirmation toasts on actions; end experiences (toast, confirmation) are polished.

## 6. Usage guidelines for venture sites

1. Include `/site-shell.css`, `/tool-finder.css`, `/brand.css` and `sites/style.css`.
2. Include `sites/app.js` (defer) for shared behaviour (theme, toasts, nav, GSAP layer).
3. Add `.reveal-up` / `.reveal-fade` / `.stagger-child` to sections you want animated on scroll.
4. Add `.btn-magnetic` to key CTAs for the magnetic micro-interaction.
5. Use `.glass` / `.glass-sm` for overlay surfaces and cards needing depth.
6. Use `.section-kicker` + `.section-header` for consistent section titling.
7. Respect `prefers-reduced-motion` — never add animations beyond the 3–4 cap.
8. Theme is stored in `localStorage` as `ss-theme`; toggle writes `data-theme="light\|dark"`.
9. Ventures: Sevenforce, Comonk, Decode Forest Pharmacy, AVP University, AVP Emart, Breakdown Factor, AVP Charitable Trust, Rakshak AI.