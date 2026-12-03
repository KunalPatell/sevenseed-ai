(function () {
  'use strict';

  const groups = [
    { name: 'Sevenseed', url: '/', tools: [
      ['API Key Vault', '/byok.html', 'Set up your own API keys for supported AI tools.', 'byok openai gemini anthropic groq'],
      ['Market Sizing', '/market-sizing.html', 'Estimate your total, serviceable, and obtainable market.', 'tam sam som startup calculator'],
      ['Startup Runway', '/startup-runway.html', 'Estimate how long your cash lasts at your current burn rate.', 'finance expenses forecast'],
      ['Pitch Deck', '/sevenseed/pitch-deck.html', 'Outline and prepare a startup pitch deck.', 'investor presentation funding'],
      ['PRD Architect', '/prd-architect.html', 'Draft a product requirements document.', 'spec product requirements'],
      ['Architecture Studio', '/architecture-studio.html', 'Plan the structure and components of a software system.', 'software system diagram'],
      ['Agentic AI Studio', '/agentic-ai-studio.html', 'Explore and configure agent workflows.', 'agenticos langgraph'],
      ['Testable QA Lab', '/testable-qa-studio.html', 'Plan quality assurance checks for your product.', 'testing test cases'],
      ['Venture Copilot', '/ask-ai.html', 'Ask questions about Sevenseed and its ventures.', 'ask ai knowledge assistant rag'],
      ['Syndicate and RUV Calculator', '/syndicate-ruv.html', 'Model a syndicate’s costs and potential returns.', 'angellist roll up vehicle spv waterfall'],
      ['Research Assistant', '/research.html', 'Ask a question and get an answer that cites real sources.', 'search perplexity sources citations wikipedia'],
      ['Diagram Studio', '/diagram-studio.html', 'Draw flowcharts and diagrams from text, with AI drafting.', 'mermaid flowchart sequence erd'],
      ['Cap Table', '/sevenseed/cap-table.html', 'Model SAFEs, ESOP and a priced round, then the exit waterfall.', 'equity dilution safe esop founder'],
      ['India Incorporation Planner', '/sevenseed/india-incorporation.html', 'Pick a company structure and get the official filing checklist.', 'private limited llp mca spice gst compliance'],
    ] },
    { name: 'AVPU', url: '/avpu/', tools: [
      ['Topic Search', '/avpu/topic-search.html', 'Find learning topics and resources.', 'course learn anything'],
      ['Learning Graph', '/avpu/learn-dag.html', 'Explore topics and their prerequisites.', 'curriculum dag'],
      ['AI Learning Path', '/avpu/ai-learning-path.html', 'Build a study plan around a learning goal.', 'roadmap curriculum'],
      ['Code Lab', '/avpu/code-lab.html', 'Practice programming with coding exercises.', 'python javascript practice'],
      ['Review Queue', '/avpu/review-queue.html', 'Review flashcards on a spaced repetition schedule.', 'anki spaced repetition study'],
      ['Learning Progress', '/avpu/progress-dashboard.html', 'Review your activity across AVPU tools.', 'dashboard progress study'],
      ['100 Days of AI', '/avpu/100-day-challenge.html', 'Work through a daily AI learning challenge.', 'course practice'],
      ['AI Mastery League', '/avpu/duo-league.html', 'Practice AI topics through short quizzes.', 'duolingo gamified diamond'],
      ['Laws of UX Lab', '/avpu/laws-of-ux.html', 'Explore how cognitive principles affect interface design.', 'design usability psychology'],
      ['Notes', '/avpu/notes.html', 'Linked markdown notes that turn Q :: A lines into flashcards.', 'obsidian backlinks markdown study'],
      ['Video to Course', '/avpu/video-course.html', 'Turn a transcript into modules, quizzes and review cards.', 'youtube transcript lecture'],
      ['Certifications', '/avpu/certifications.html', 'Take a graded exam and earn a verifiable certificate.', 'exam certificate'],
      ['Verify a Certificate', '/avpu/verify.html', 'Check that an AVPU certificate ID is real.', 'verify credential'],
    ] },
    { name: 'Comonk AI', url: '/comonk/', tools: [
      ['Resume Analyzer', '/comonk/resume-analyzer.html', 'Review a resume for gaps and improvements.', 'ats cv job application'],
      ['Resume Builder', '/comonk/resume-builder.html', 'Create and edit a resume.', 'ats cv template job application'],
      ['Mock Interview', '/comonk/mock-interview.html', 'Practice answering interview questions.', 'career job interview preparation'],
      ['CTC Calculator', '/comonk/ctc-calculator.html', 'Break down compensation and estimate take-home pay.', 'salary payroll income'],
      ['Salary Insights', '/comonk/salary-insights.html', 'Explore compensation information by job role.', 'salary pay career'],
      ['Technical Interview Arena', '/comonk/interview-arena.html', 'Practice coding and behavioral interview questions.', 'technical job preparation'],
      ['Marketing Examples', '/comonk/marketing-examples.html', 'Review examples and breakdowns of marketing tactics.', 'before after growth teardowns'],
      ['Coding Patterns', '/comonk-ai/coding-patterns.html', 'Practise 17 interview coding patterns with spaced review.', 'leetcode dsa sliding window two pointers'],
      ['Interview Scorecard', '/interview-radar.html', 'Rate candidates 1–5 with written evidence and compare them fairly.', 'hiring interviewer panel candidate evaluation rubric'],
    ] },
    { name: 'AVP eMart', url: '/avp-emart/', tools: [
      ['Price Watchlist', '/avp-emart/price-tracker.html', 'Save product links and record prices as you check them.', 'price tracker trend shopping deal buyhatke'],
      ['Spec Comparison', '/avp-emart/spec-compare.html', 'Compare product specifications side by side.', 'versus laptop phone shopping'],
      ['Price Comparator', '/price-comparator.html', 'Compare prices from different listings.', 'shopping offers retailers'],
      ['Barcode Scanner', '/avp-emart/barcode-scanner.html', 'Scan or enter a barcode to look up a product.', 'shopping ean upc'],
      ['Smart Compare', '/avp-emart/smart-compare.html', 'Live listings across stores, or store search links when no live data.', 'compare prices stores deal radar shopping'],
      ['Pricing Intelligence Lab', '/avp-emart/pricing-intelligence.html', 'Model price and demand scenarios.', 'elasticity dynamic retail'],
      ['Buy Decision', '/avp-emart/buy-decision.html', 'Compare offers by their real total after discounts, card offers and EMI.', 'compare offers emi shortlist landed price'],
    ] },
    { name: 'Decode Forest Pharmacy', url: '/pharmacy/', tools: [
      ['Hospital Finder', '/pharmacy/hospital-finder.html', 'Find nearby hospitals using your location or search area.', 'healthcare clinic emergency'],
      ['Prescription Helper', '/pharmacy/generic-finder.html', 'Read a prescription into a daily plan, see the generic to ask for, and your real savings.', 'generic jan aushadhi prescription ocr dose brand salt'],
      ['Lab Report Decoder', '/pharmacy/lab-decoder.html', 'Look up terms used in lab reports.', 'blood test results health'],
      ['Medicine Reminders', '/pharmacy/medicine-reminders.html', 'Set up a medication schedule.', 'tablet dose alarm'],
      ['Interaction Checker', '/pharmacy/interaction-checker.html', 'Look up information about medicine interactions.', 'drug combination pharmacy'],
      ['Drug Interaction Matrix', '/decode-forest-pharmacy/drug-interaction.html', 'Explore medicine interaction and scheduling information.', 'medication pharmacy dosage'],
      ['Clinical Protocols', '/decode-forest-pharmacy/clinical-protocols.html', 'Browse reference material on procedures and rehabilitation.', 'surgical care physical therapy'],
    ] },
    { name: 'AVP Charitable Trust', url: '/trust/', tools: [
      ['Volunteer Portal', '/trust/volunteer-portal.html', 'Explore ways to volunteer with the trust.', 'charity nonprofit community'],
      ['Donation Tax Calculator', '/trust/tax-exemption.html', 'Estimate donation deductions under Section 80G.', 'donor tax exemption receipt'],
      ['Donation Impact Estimator', '/trust/impact-estimator.html', 'Estimate what a contribution could support.', 'giving charity cost beneficiary'],
      ['Charitable Trust Ledger', '/charitable-trust.html', 'Open the trust’s donation and impact workspace.', 'donor transparency'],
      ['CSR Grant Auditor', '/avp-charitable-trust/csr-grant-auditor.html', 'Review corporate giving and documentation scenarios.', 'section 135 csr form 10be'],
      ['Charity Health Check', '/trust/charity-health.html', "Work out ratios from a charity's filed accounts.", 'ngo program expense ratio audit'],
    ] },
    { name: 'Rakshak AI', url: '/rakshak-ai/', tools: [
      ['Cyber Complaint', '/rakshak-ai/cyber-complaint.html', 'Organize details for a suspected cybercrime report.', 'fraud scam police help'],
      ['Password Checker', '/rakshak-ai/password-checker.html', 'Assess password strength.', 'security login'],
      ['URL Risk Scanner', '/rakshak-ai/url-risk-scanner.html', 'Check a URL for common risk signals.', 'website phishing suspicious link'],
      ['Legal Rights', '/rakshak-ai/legal-rights.html', 'Find information about rights and reporting options.', 'law safety police'],
      ['Threat Radar', '/rakshak-ai/threat-radar.html', 'Open the incident review workspace.', 'sentinel cctv incident command'],
      ['Motion Detection Sandbox', '/rakshak-ai/cv-sandbox.html', 'Detect movement from your webcam in the browser.', 'camera motion cctv intrusion'],
      ['DPDP Privacy Auditor', '/rakshak-ai/dpdp-auditor.html', 'Review data privacy practices against a checklist.', 'dpdp compliance pii'],
      ['Scam Message Checker', '/rakshak-ai/scam-message-checker.html', 'Paste an SMS or WhatsApp message to spot scam tricks and report it.', 'sms whatsapp fraud otp kyc digital arrest chakshu 1930'],
    ] },
    { name: 'Breakdown Factor', url: '/breakdown/', tools: [
      ['BOQ Estimator', '/breakdown/boq-estimator.html', 'Estimate construction quantities and costs.', 'bill of quantities building'],
      ['Punch List', '/breakdown/defect-scanner.html', 'Log site defects with photos, even offline, and export them.', 'defect scanner crack inspection snagging punch list'],
      ['RCC Estimator', '/breakdown/rcc-estimator.html', 'Estimate reinforced concrete materials.', 'cement steel structure construction'],
      ['Crack Forensics', '/breakdown-factor/crack-forensics.html', 'Record concrete inspection observations and test readings.', 'ndt schmidt hammer cpwd repair'],
      ['Plan Takeoff', '/breakdown/plan-takeoff.html', 'Measure lengths and areas on an uploaded plan and build a BOQ.', 'drawing measure quantity scale'],
    ] },
    { name: 'Sevenforce', url: '/sevenforce/', tools: [
      ['Sevenforce App', '/sevenforce/app/', 'Open the Sevenforce workspace for teams.', 'launch business agents'],
      ['Brain AI', '/sevenforce/brain-ai.html', 'Explore shared memory and AI team roles.', 'agents assistant employees'],
      ['Workflows', '/sevenforce/workflows.html', 'Build and manage business workflows.', 'automation operations process'],
      ['WhatsApp Workspace', '/sevenforce/waba-automation-hub.html', 'Manage WhatsApp tools with your own Cloud API account.', 'waba meta crm chatbot'],
      ['Omnichannel Connectors', '/sevenforce/omnichannel-hub.html', 'Explore integrations for chat, payments, and commerce.', 'telegram shopify stripe razorpay'],
      ['Engineering Terminal', '/sevenforce/devin-terminal.html', 'Plan engineering tasks and review verification steps.', 'devin automusk coding spec plan verify'],
      ['Recruiter Outreach', '/sevenforce/recruiter-reachout.html', 'Draft outreach sequences for candidates.', 'recruiting workforce outbound'],
      ['Growth Teardowns', '/sevenforce/growth-teardown.html', 'Explore examples of how startups build growth loops.', 'growth loops founder flywheel'],
      ['Automations', '/sevenforce/automations.html', 'Run AI steps on a schedule or from a signed webhook, with approval.', 'triggers schedule webhook cron runs'],
    ] },
  ];

  const tools = groups.flatMap(({ name, tools }) => tools.map(([title, url, description, keywords]) => (
    { title, url, description, keywords, group: name }
  )));
  const ventures = groups.map(({ name, url }) => (
    { title: name, url, description: 'Explore the venture and its tools.', group: 'Venture' }
  ));
  const popular = [
    '/avpu/topic-search.html',
    '/comonk/resume-analyzer.html',
    '/avp-emart/price-tracker.html',
    '/pharmacy/hospital-finder.html',
    '/market-sizing.html',
    '/sevenforce/app/',
  ].map(url => tools.find(tool => tool.url === url));

  function normalize(value) {
    return value.toLowerCase().normalize('NFKD').replace(/[\u0300-\u036f]/g, '')
      .replace(/[^a-z0-9]+/g, ' ').trim();
  }

  function words(value) {
    return normalize(value || '').split(' ').filter(Boolean);
  }

  function oneEditAway(a, b) {
    if (a.length < 4 || Math.abs(a.length - b.length) > 1) return false;
    let index = 0;
    while (index < a.length && a[index] === b[index]) index++;
    if (a.length < b.length) return a.slice(index) === b.slice(index + 1);
    if (a.length > b.length) return a.slice(index + 1) === b.slice(index);
    return a.slice(index + 1) === b.slice(index + 1) ||
      (a[index] === b[index + 1] && a[index + 1] === b[index] && a.slice(index + 2) === b.slice(index + 2));
  }

  function rank(items, query) {
    const normalized = normalize(query);
    if (!normalized) return items;
    const terms = normalized.split(' ');
    return items.map(item => {
      const title = normalize(item.title);
      const titleWords = words(title);
      const keywords = words([item.group, item.keywords, item.description].filter(Boolean).join(' '));
      let score = title === normalized ? 50 : title.startsWith(normalized) ? 20 : 0;
      for (const term of terms) {
        if (titleWords.includes(term)) score += 10;
        else if (titleWords.some(word => word.startsWith(term))) score += 7;
        else if (keywords.includes(term)) score += 5;
        else if (term.length >= 2 && keywords.some(word => word.startsWith(term))) score += 3;
        else if ([...titleWords, ...keywords].some(word => oneEditAway(term, word))) score += 1;
        else return { item, score: 0 };
      }
      return { item, score };
    }).filter(match => match.score > 0).sort((a, b) => b.score - a.score).map(match => match.item);
  }

  function localEntries() {
    const data = document.getElementById('ssData');
    if (!data) return [];
    const { sections = [], services = [], faqs = [] } = JSON.parse(data.textContent);
    function entry(title, url, keywords) {
      return { title, url, keywords, group: 'On this page' };
    }
    return [
      ...sections.map(section => entry(section.label, section.hash)),
      ...services.map(service => entry(service.name, '#services', service.desc)),
      ...faqs.map(faq => entry(faq.q, '#faq', faq.a)),
    ].filter(item => item.url?.startsWith('#') && document.getElementById(item.url.slice(1)));
  }

  function isSearchShortcut(event) {
    return !event.defaultPrevented && !event.isComposing && !event.repeat &&
      !event.altKey && !event.shiftKey && (event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'k';
  }

  function resultLink(item) {
    const link = document.createElement('a');
    link.href = item.url;
    const title = document.createElement('strong');
    title.textContent = item.title;
    const group = document.createElement('span');
    group.className = 'tool-finder-group';
    group.textContent = item.group;
    link.append(title, group);
    if (item.description) {
      const description = document.createElement('span');
      description.className = 'tool-finder-description';
      description.textContent = item.description;
      link.append(description);
    }
    return link;
  }

  function setupDialog(dialog) {
    dialog.innerHTML = `
      <form method="dialog" class="tool-finder-heading">
        <h2 id="toolFinderTitle">Find a tool</h2>
        <button class="tool-finder-close" aria-label="Close search" type="submit">×</button>
      </form>
      <div class="tool-finder-search">
        <label for="cmdkInput">Search tools, ventures, or this page</label>
        <input id="cmdkInput" type="text" role="combobox" aria-autocomplete="list"
          aria-expanded="true" aria-controls="cmdkList" autocomplete="off" enterkeyhint="go" autofocus
          placeholder="Try resume, price watchlist, or hospital">
      </div>
      <p class="tool-finder-status" role="status"></p>
      <div id="cmdkList" class="tool-finder-results" role="listbox" aria-label="Search results"></div>
      <footer class="tool-finder-footer">
        <a href="/workstations.html">Browse all listed tools</a>
        <span aria-hidden="true"><kbd>↑</kbd> <kbd>↓</kbd> <kbd>Enter</kbd> <kbd>Esc</kbd></span>
      </footer>
    `;
    const input = dialog.querySelector('#cmdkInput');
    const list = dialog.querySelector('#cmdkList');
    const status = dialog.querySelector('.tool-finder-status');
    const searchable = [...tools, ...ventures, ...localEntries()];
    let options = [];
    let selected = -1;
    let opener;

    function select(index, scroll = false) {
      options[selected]?.setAttribute('aria-selected', 'false');
      selected = index;
      if (!options[index]) {
        input.removeAttribute('aria-activedescendant');
        return;
      }
      options[index].setAttribute('aria-selected', 'true');
      input.setAttribute('aria-activedescendant', options[index].id);
      if (scroll) options[index].scrollIntoView({ block: 'nearest' });
    }

    function render() {
      const query = input.value.trim();
      const matches = query ? rank(searchable, query) : popular;
      selected = -1;
      options = matches.slice(0, 10).map((item, index) => {
        const link = resultLink(item);
        link.className = 'tool-finder-option';
        link.id = 'tool-finder-option-' + index;
        link.tabIndex = -1;
        link.setAttribute('role', 'option');
        link.setAttribute('aria-selected', 'false');
        return link;
      });
      list.replaceChildren(...options);
      list.hidden = options.length === 0;
      list.scrollTop = 0;
      status.textContent = query
        ? (options.length ? 'Showing ' + options.length + ' of ' + matches.length + ' matching results' : 'No matches. Try a different word or browse the directory.')
        : 'Popular tools';
      select(options.length ? 0 : -1);
    }

    function open(trigger) {
      if (dialog.open) return;
      opener = trigger;
      input.value = '';
      render();
      dialog.showModal();
    }

    document.querySelectorAll('#searchBtn, [data-tool-finder-open]').forEach(trigger => {
      trigger.setAttribute('aria-haspopup', 'dialog');
      trigger.setAttribute('aria-keyshortcuts', 'Control+k Meta+k');
      trigger.addEventListener('click', event => {
        if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
        event.preventDefault();
        open(trigger);
      });
    });
    document.addEventListener('keydown', event => {
      if (!isSearchShortcut(event)) return;
      event.preventDefault();
      if (dialog.open) dialog.close();
      else open(document.activeElement);
    }, true);

    input.addEventListener('input', render);
    input.addEventListener('keydown', event => {
      if (event.isComposing || !options.length) return;
      if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
        event.preventDefault();
        const direction = event.key === 'ArrowDown' ? 1 : -1;
        select((selected + direction + options.length) % options.length, true);
      } else if (event.key === 'Enter') {
        event.preventDefault();
        options[selected].click();
      }
    });
    dialog.addEventListener('click', event => {
      if (event.target === dialog) dialog.close();
      const link = event.target.closest('.tool-finder-option');
      const hash = link?.getAttribute('href');
      if (!hash?.startsWith('#') || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
      const section = document.getElementById(hash.slice(1));
      if (!section) return;
      dialog.close();
      // Restore focus to the section once the browser follows the fragment link.
      opener = section;
      if (!section.hasAttribute('tabindex')) section.tabIndex = -1;
    });
    dialog.addEventListener('close', () => {
      if (!dialog.open) opener?.focus({ preventScroll: true });
    });
  }

  function setupDirectory(directory) {
    const filters = directory.querySelector('.tool-directory-filters');
    const input = directory.querySelector('#toolDirectorySearch');
    const select = directory.querySelector('#toolDirectoryVenture');
    const status = directory.querySelector('.tool-directory-status');
    const results = directory.querySelector('.tool-directory-results');
    groups.forEach(({ name }) => select.add(new Option(name, name)));

    function render() {
      const candidates = select.value ? tools.filter(tool => tool.group === select.value) : tools;
      const matches = rank(candidates, input.value);
      status.textContent = matches.length
        ? matches.length + (matches.length === 1 ? ' tool' : ' tools')
        : 'No matching tools. Try a different search or venture.';
      results.replaceChildren(...matches.map(item => {
        const link = resultLink(item);
        link.className = 'tool-directory-card';
        return link;
      }));
    }

    filters.hidden = false;
    filters.addEventListener('submit', event => event.preventDefault());
    input.addEventListener('input', render);
    select.addEventListener('change', render);
    document.addEventListener('keydown', event => {
      if (!isSearchShortcut(event)) return;
      event.preventDefault();
      input.focus();
      input.select();
    }, true);
    render();
  }

  const dialog = document.getElementById('cmdkOverlay');
  if (dialog && typeof dialog.showModal === 'function') setupDialog(dialog);
  const directory = document.getElementById('toolDirectory');
  if (directory) setupDirectory(directory);
})();
