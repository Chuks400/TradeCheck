(() => {
  'use strict';
  let activeTab = 'sample';
  let lastReport = null;
  let geminiEnabled = false;
  let geminiKeyConfigured = false;
  const $ = (id) => document.getElementById(id);

  function setGeminiEnabled(enabled) {
    geminiEnabled = Boolean(enabled);
    const button = $('geminiToggle');
    button.classList.toggle('on', geminiEnabled);
    button.classList.toggle('off', !geminiEnabled);
    button.setAttribute('aria-pressed', String(geminiEnabled));
    $('geminiToggleState').textContent = geminiEnabled ? 'ON' : 'OFF';
  }

  async function loadGeminiStatus() {
    try {
      const response = await fetch('/api/gemini/status', {cache:'no-store'});
      const status = await response.json();
      geminiKeyConfigured = response.ok && status.configured === true;
      $('geminiKeyStatus').textContent = geminiKeyConfigured
        ? 'API key configured locally · ' + String(status.model || 'Gemini') + ' · no key is displayed'
        : 'API key not configured · run configure_gemini.py on this laptop first';
      $('geminiKeyStatus').className = 'gemini-key-status ' + (geminiKeyConfigured ? 'ready' : 'missing');
    } catch (_) {
      geminiKeyConfigured = false;
      $('geminiKeyStatus').textContent = 'Could not check local Gemini key status.';
      $('geminiKeyStatus').className = 'gemini-key-status missing';
    }
  }

  $('geminiToggle').addEventListener('click', () => {
    if (activeTab !== 'upload') {
      const uploadTab = tabs.find(t => t.dataset.tab === 'upload');
      if (uploadTab) uploadTab.click();
      if (!geminiKeyConfigured) {
        $('errorBox').textContent = 'Gemini API key is not configured. Run configure_gemini.py first.';
        $('errorBox').classList.remove('hidden');
        return;
      }
      $('errorBox').classList.add('hidden');
      setGeminiEnabled(true);
      return;
    }
    if (!geminiEnabled && !geminiKeyConfigured) {
      $('errorBox').textContent = 'Gemini is not configured yet. Run configure_gemini.py on this laptop, then refresh TradeCheck.';
      $('errorBox').classList.remove('hidden');
      return;
    }
    $('errorBox').classList.add('hidden');
    setGeminiEnabled(!geminiEnabled);
  });

  async function loadOllamaVisionStatus() {
    const node = $('ollamaVisionStatus');
    try {
      const response = await fetch('/api/ollama/status', {cache:'no-store'});
      const status = await response.json();
      if (status.available && status.vision_model_installed) {
        node.textContent = 'Ollama online · ' + String(status.vision_model) + ' installed · available for local vision OCR';
        node.className = 'gemini-key-status ready';
        $('useLocalVision').disabled = false;
      } else if (status.available) {
        node.textContent = 'Ollama online, but Qwen3-VL is not installed. Run: ollama pull qwen3-vl:2b-instruct';
        node.className = 'gemini-key-status missing';
        $('useLocalVision').disabled = true;
      } else {
        node.textContent = 'Ollama is not responding on localhost:11434. Start Ollama, then refresh this page.';
        node.className = 'gemini-key-status missing';
        $('useLocalVision').disabled = true;
      }
    } catch (_) {
      node.textContent = 'Could not check local Ollama availability.';
      node.className = 'gemini-key-status missing';
      $('useLocalVision').disabled = true;
    }
  }

  loadGeminiStatus();
  loadOllamaVisionStatus();
  const escapeHtml = (s) => String(s === null || s === undefined ? '—' : s).replace(/[&<>"']/g, (c) => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const tabs = [...document.querySelectorAll('[data-tab]')];
  tabs.forEach(tab => tab.addEventListener('click', () => {
    activeTab = tab.dataset.tab;
    if (activeTab !== 'upload') setGeminiEnabled(false);
    tabs.forEach(t => { const selected = t === tab; t.classList.toggle('active',selected); t.setAttribute('aria-selected', String(selected)); });
    ['sample','upload','text'].forEach(n => $('tab-'+n).classList.toggle('hidden', n !== activeTab));
    $('errorBox').classList.add('hidden');
  }));

  async function getSamples() {
    try {
      const response = await fetch('/api/samples');
      const list = await response.json();
      const descriptions = Object.fromEntries(list.map(it => [it.id, it.description]));
      const update = () => { $('caseDescription').textContent = descriptions[$('sampleCase').value] || ''; };
      $('sampleCase').addEventListener('change', update);
      update();
    } catch (e) { /* Defaults still work if catalogue fetch fails */ }
  }
  getSamples();

  [['invoiceFile','invoiceName'],['packingFile','packingName'],['bolFile','bolName'],['cooFile','cooName'],['declFile','declName']].forEach(([input,label]) => {
    $(input).addEventListener('change', () => { $(label).textContent = $(input).files?.[0]?.name || 'Choose PDF (max 8 MB)'; });
  });
  const toBase64 = async file => {
    if (!file) throw new Error('Choose both PDF documents.');
    if (!file.name.toLowerCase().endsWith('.pdf')) throw new Error('Only PDF files are supported.');
    if (file.size > 8*1024*1024) throw new Error('Each PDF must be 8 MB or smaller.');
    const bytes = await file.arrayBuffer();
    let chunk = '';
    const raw = new Uint8Array(bytes);
    for (let i=0;i<raw.length;i+=8192) chunk += String.fromCharCode(...raw.subarray(i,i+8192));
    return btoa(chunk);
  };

  $('runButton').addEventListener('click', async () => {
    $('errorBox').classList.add('hidden');
    $('runButton').disabled = true;
    $('runLabel').textContent = 'Checking documents...';
    $('runIcon').textContent = '◌';
    try {
      let data;
      if (activeTab === 'sample') data = {mode:'sample',sample:$('sampleCase').value,extra_case:$('extraCase').value};
      else if (activeTab === 'text') data = {mode:'text',invoice_text:$('invoiceText').value, packing_text:$('packingText').value,bol_text:$('bolText').value,coo_text:$('cooText').value,decl_text:$('declText').value};
      else {
        const inv = $('invoiceFile').files?.[0], pack = $('packingFile').files?.[0];
        if (!inv || !pack) throw new Error('Please select both an invoice and a packing list PDF.');
        const [i,p] = await Promise.all([toBase64(inv),toBase64(pack)]);
        data = {mode:'upload',invoice_base64:i,packing_base64:p,invoice_name:inv.name,packing_name:pack.name};
        for (const kind of ['bol','coo','decl']) {
          const f = $(kind+'File').files?.[0];
          if (f) {
            data[kind+'_base64'] = await toBase64(f);
            data[kind+'_name'] = f.name;
          }
        }
      }
      data.use_llm = $('useLlm').checked;
      data.use_gemini_ocr = geminiEnabled && activeTab === 'upload';
      data.use_local_vision = $('useLocalVision').checked && activeTab === 'upload';
      data.vision_model = $('visionModel').value.trim() || 'qwen3-vl:2b-instruct';
      if (data.use_gemini_ocr && !geminiKeyConfigured) throw new Error('Gemini API key is not configured on this computer.');
      data.llm_model = $('llmModel').value.trim() || 'qwen2.5:3b';
      const response = await fetch('/api/review',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)});
      const result = await response.json();
      if (!response.ok) throw new Error(result.error || 'Unable to review documents.');
      lastReport = result;
      renderReport(result);
      $('results').scrollIntoView({behavior:'smooth',block:'start'});
    } catch(e) {
      $('errorBox').textContent = e.message || 'An unexpected error occurred.';
      $('errorBox').classList.remove('hidden');
    } finally {
      $('runButton').disabled = false;
      $('runLabel').textContent = 'Run document checks';
      $('runIcon').textContent = '↗';
      // Gemini is a one-run opt-in: never leave cloud OCR armed for the next test.
      setGeminiEnabled(false);
    }
  });

  function renderReport(result) {
    $('emptyState').classList.add('hidden');
    $('reportView').classList.remove('hidden');
    ['exportJson','exportCsv'].forEach(id => $(id).disabled = false);
    const risk = result.status;
    $('riskBanner').className='risk-banner '+risk;
    const llm = result.llm || {status:'disabled'};
    let llmMessage = 'LLM OFF — deterministic rules and basic NLP similarity only.';
    if (llm.status === 'applied') {
      const added = Object.values(llm.added_fields || {}).reduce((n,fields) => n + fields.length, 0);
      llmMessage = 'LOCAL LLM ACTIVE ('+String(llm.model)+') — '+String(llm.documents_processed)+' document(s) processed; '+added+' new field(s) extracted and source-checked. Verify original documents.';
    } else if (llm.status === 'fallback') {
      llmMessage = 'LLM UNAVAILABLE — rule-only review completed. '+String(llm.warning || 'Check Ollama installation.');
    }
    const ocr = result.ocr || {};
    const localPages = Object.values(ocr.page_coverage || {}).flat().filter(p => p.method === 'qwen3-vl');
    const corroboratedPages = localPages.filter(p => p.independent_corroboration === 'matched').length;
    if (ocr.status === 'applied') {
      const providers = [...new Set((ocr.pages_processed || []).map(p => p.provider || 'gemini'))];
      llmMessage += ' | VISION OCR (' + providers.join(' + ') + ') — ' + (ocr.pages_processed || []).length + ' page(s) transcribed; missing or unreadable fields are routed for review.';
    }
    else if (ocr.status === 'fallback' || ocr.status === 'partial_failure') llmMessage += ' | ' + (ocr.local_vision_enabled ? 'LOCAL VISION' : 'GEMINI OCR') + ' ' + (ocr.status === 'partial_failure' ? 'PARTIAL' : 'FALLBACK') + ' — ' + String(ocr.warning || 'Some pages remain unverified; inspect the originals.');
    if (localPages.length) {
      llmMessage += ' | Independent Windows OCR: ' + corroboratedPages + '/' + localPages.length + ' local scanned pages corroborated; disagreements remain in manual review.';
      const fieldEvidence = localPages.map(page => page.independent_field_evidence).filter(Boolean);
      const supported = fieldEvidence.reduce((n, item) => n + (item.supported_values || 0), 0);
      const examined = fieldEvidence.reduce((n, item) => n + (item.examined_values || 0), 0);
      if (examined) llmMessage += ' | Candidate OCR cell matches: ' + supported + '/' + examined + '; see issue details for unconfirmed fields (not an approval).';
    }
    $('llmStatus').textContent = llmMessage;
    $('llmStatus').className = 'llm-status '+(llm.status === 'applied' || ocr.status === 'applied' ? 'active' : llm.status === 'fallback' || ocr.status === 'fallback' || ocr.status === 'partial_failure' ? 'fallback' : '');
    const addedPerDoc = Object.entries(llm.added_fields || {}).filter(([,fields]) => fields && fields.length);
    if (addedPerDoc.length) {
      $('llmAddedFields').textContent = 'Model-extracted fields — ' + addedPerDoc.map(([kind,fields]) => kind + ': ' + fields.join(', ')).join('; ') + '. Confirm them against the originals; findings based only on these values stop at amber.';
    }
    $('llmAddedFields').classList.toggle('hidden', !addedPerDoc.length);
    const labels = {green:'GREEN — NO ISSUES DETECTED',amber:'AMBER — HUMAN REVIEW NEEDED',red:'RED — INVESTIGATE BEFORE APPROVAL'};
    const notes = {green:'No problems were detected by the checks available in this prototype. Not a customs approval.',amber:'One or more fields need human confirmation before the documents are finalised.',red:'One or more discrepancies or invalid fields were found. Correct them before finalising.'};
    $('riskLabel').textContent=labels[risk]||risk;
    $('riskNote').textContent=notes[risk]||'';
    $('riskIcon').textContent={green:'✓',amber:'!',red:'×'}[risk]||'●';
    $('checks').textContent=result.summary.checks;
    $('passed').textContent=result.summary.passed;
    $('flags').textContent=result.summary.flags;
    $('speed').textContent=result.summary.processing_ms+' ms';
    $('issueCount').textContent=`${result.issues.length} issue${result.issues.length===1?'':'s'}`;
    if (result.issues.length===0) $('issuesList').innerHTML='<div class="no-issues">✓ No issues detected by the implemented checks. This is not a guarantee that documents are legally correct.</div>';
    else $('issuesList').innerHTML=result.issues.map(it => `<div class="issue ${escapeHtml(it.severity)}"><div class="title"><span>${escapeHtml(it.label)} — ${escapeHtml(it.code.replaceAll('_',' ').toLowerCase())}</span><span class="level">${escapeHtml(it.severity).toUpperCase()}</span></div><p>${escapeHtml(it.detail)}</p><p><strong>Recommended action:</strong> ${escapeHtml(it.action)}</p></div>`).join('');
    const rowFlag = (status) => status === 'mismatch' ? 'row-flag-red' : status === 'review' ? 'row-flag-amber' : '';
    $('compareRows').innerHTML=result.comparisons.map(it => `<tr class="${rowFlag(it.status)}"><td>${escapeHtml(it.label)}</td><td>${escapeHtml(it.invoice)}</td><td>${escapeHtml(it.packing)}</td><td><span class="status ${escapeHtml(it.status)}">${escapeHtml(it.status)}</span></td></tr>`).join('');
    const lineItems = result.line_items || {};
    const lineRows = lineItems.comparisons || [];
    const lineSummary = lineItems.summary || {};
    $('lineItemsPanel').classList.toggle('hidden', !lineItems.invoice?.length && !lineItems.packing?.length);
    $('lineItemsSummary').textContent = (lineSummary.matched_rows || 0) + ' matched of ' + (lineSummary.invoice_rows || 0) + ' invoice / ' + (lineSummary.packing_rows || 0) + ' packing rows';
    $('lineItemRows').innerHTML = lineRows.map(item => {
      const a = item.invoice_row || {}, b = item.packing_row || {};
      const label = a.sku || b.sku || a.description || b.description || 'Unidentified';
      const quantity = (a.quantity || '—') + ' / ' + (b.quantity || '—');
      const status = item.status === 'mismatch' || item.status === 'red' ? 'mismatch' : item.status === 'review' ? 'review' : 'match';
      return `<tr class="${rowFlag(status)}"><td>${escapeHtml(a.row_number ?? '—')}</td><td>${escapeHtml(b.row_number ?? '—')}</td><td>${escapeHtml(label)}</td><td>${escapeHtml(quantity)}</td><td><span class="status ${status}">${status}</span></td></tr>`;
    }).join('');
    $('invoiceFields').textContent=JSON.stringify(result.invoice_fields,null,2);
    $('packingFields').textContent=JSON.stringify(result.packing_fields,null,2);
    const extra = result.extra_comparisons || [];
    $('extraResults').classList.toggle('hidden', !extra.length);
    $('extraRows').innerHTML=extra.map(it => `<tr class="${rowFlag(it.status)}"><td>${escapeHtml(it.document)}</td><td>${escapeHtml(it.label)}</td><td>${escapeHtml(it.reference_source)}: ${escapeHtml(it.reference)}</td><td>${escapeHtml(it.document_value)}</td><td><span class="status ${escapeHtml(it.status)}">${escapeHtml(it.status)}</span></td></tr>`).join('');
    $('extraFields').textContent=JSON.stringify(result.extra_fields || {},null,2);
    $('limitations').innerHTML=result.limitations.map(i=>'<li>'+escapeHtml(i)+'</li>').join('');
  }
  function download(name,type,contents) {
    const blob = new Blob([contents],{type});
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');a.href=url;a.download=name;a.click();
    setTimeout(()=>URL.revokeObjectURL(url),1500);
  }
  $('exportJson').addEventListener('click',()=>{if(lastReport)download('tradecheck_review.json','application/json',JSON.stringify(lastReport,null,2));});
  $('exportCsv').addEventListener('click',()=>{
    if (!lastReport) return;
    const csvEscape=s => {
      let t=String(s??'');
      if (/^[=+@\-\t\r]/.test(t)) t="'"+t; // avoid spreadsheet formula injection
      return '"'+t.replaceAll('"','""')+'"';
    };
    let rows=[['Document','Field','Reference','Observed value','Status']];
    lastReport.comparisons.forEach(i=>rows.push(['Invoice vs packing list',i.label,i.invoice,i.packing,i.status]));
    (lastReport.extra_comparisons || []).forEach(i=>rows.push([i.document,i.label,i.reference,i.document_value,i.status]));
    download('tradecheck_comparison.csv','text/csv;charset=utf-8','\ufeff'+rows.map(row=>row.map(csvEscape).join(',')).join('\r\n'));
  });
})();
