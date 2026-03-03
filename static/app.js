(function () {
  'use strict';

  const titles = {
    overview: 'Overview',
    assistant: 'AI Assistant',
    story1: 'Team Capacity',
    story2: 'Feature Timeline',
    story3: 'Composite Risk',
    story4: 'Policy Compliance'
  };

  const pageTitle = document.getElementById('pageTitle');
  const navItems = document.querySelectorAll('.nav-item[data-section]');
  const navDropdownItems = document.querySelectorAll('.nav-dropdown-item[data-section]');
  const panels = document.querySelectorAll('.panel');
  const overviewDropdownTrigger = document.getElementById('overviewDropdownTrigger');
  const overviewDropdownMenu = document.getElementById('overviewDropdownMenu');

  function showSection(sectionId) {
    const id = sectionId || 'overview';
    panels.forEach(function (p) {
      p.classList.toggle('active', p.id === 'panel-' + id);
    });
    navItems.forEach(function (n) {
      n.classList.toggle('active', n.getAttribute('data-section') === id);
    });
    navDropdownItems.forEach(function (n) {
      n.classList.toggle('active', n.getAttribute('data-section') === id);
    });
    if (pageTitle) {
      pageTitle.textContent = titles[id] || 'Overview';
    }
    window.location.hash = id === 'overview' ? '' : id;
  }

  if (overviewDropdownTrigger && overviewDropdownMenu) {
    overviewDropdownTrigger.addEventListener('click', function () {
      const expanded = overviewDropdownTrigger.getAttribute('aria-expanded') === 'true';
      overviewDropdownTrigger.setAttribute('aria-expanded', !expanded);
      overviewDropdownMenu.classList.toggle('is-open', !expanded);
      if (!expanded) showSection('overview');
    });
  }

  navDropdownItems.forEach(function (item) {
    item.addEventListener('click', function (e) {
      e.preventDefault();
      showSection(item.getAttribute('data-section'));
    });
  });

  function getSectionFromHash() {
    const hash = (window.location.hash || '').replace('#', '').toLowerCase();
    return titles[hash] ? hash : 'overview';
  }

  navItems.forEach(function (item) {
    item.addEventListener('click', function (e) {
      e.preventDefault();
      showSection(item.getAttribute('data-section'));
    });
  });

  window.addEventListener('hashchange', function () {
    showSection(getSectionFromHash());
  });

  showSection(getSectionFromHash());

  // ----- AI Assistant (only when elements exist) -----
  const fromDate = document.getElementById('fromDate');
  const toDate = document.getElementById('toDate');
  const teamName = document.getElementById('teamName');
  const totalTeamMembers = document.getElementById('totalTeamMembers');
  const minimumRequired = document.getElementById('minimumRequired');
  const approvedLeavesInWindow = document.getElementById('approvedLeavesInWindow');
  const leaveBalance = document.getElementById('leaveBalance');
  const csvFile = document.getElementById('csvFile');
  const uploadCsv = document.getElementById('uploadCsv');
  const uploadStatus = document.getElementById('uploadStatus');
  const orangehrmUrl = document.getElementById('orangehrmUrl');
  const orangehrmToken = document.getElementById('orangehrmToken');
  const fetchLeaves = document.getElementById('fetchLeaves');
  const orangehrmStatus = document.getElementById('orangehrmStatus');
  const predictBtn = document.getElementById('predictBtn');
  const predictStatus = document.getElementById('predictStatus');
  const predictResult = document.getElementById('predictResult');

  var lastFetchedLeaves = [];

  if (fromDate && toDate) {
    function setDefaultDates() {
      const t = new Date();
      const to = new Date(t);
      to.setDate(to.getDate() + 5);
      fromDate.value = t.toISOString().slice(0, 10);
      toDate.value = to.toISOString().slice(0, 10);
    }
    setDefaultDates();
  }

  function api(path, options) {
    var url = path.startsWith('http') ? path : (window.location.origin + '/api' + path);
    return fetch(url, {
      headers: Object.assign({ 'Content-Type': 'application/json' }, options.headers || {}),
      method: options.method || 'GET',
      body: options.body
    }).then(function (r) { return r.json().catch(function () { return {}; }); });
  }

  if (uploadCsv && csvFile) {
    uploadCsv.addEventListener('click', async function () {
      if (!csvFile.files.length) {
        uploadStatus.textContent = 'Please select a CSV file.';
        uploadStatus.className = 'status error';
        return;
      }
      var form = new FormData();
      form.append('file', csvFile.files[0]);
      uploadStatus.textContent = 'Uploading…';
      uploadStatus.className = 'status';
      try {
        var res = await fetch(window.location.origin + '/api/upload/csv', { method: 'POST', body: form });
        var data = await res.json();
        if (data.error) {
          uploadStatus.textContent = data.error;
          uploadStatus.className = 'status error';
          return;
        }
        uploadStatus.textContent = 'Uploaded: ' + (data.projectsCount || 0) + ' projects, ' + (data.teamsCount || 0) + ' teams.';
        uploadStatus.className = 'status success';
      } catch (e) {
        uploadStatus.textContent = 'Upload failed: ' + e.message;
        uploadStatus.className = 'status error';
      }
    });
  }

  if (fetchLeaves) {
    fetchLeaves.addEventListener('click', async function () {
      var from = fromDate && fromDate.value;
      var to = toDate && toDate.value;
      if (!from || !to) {
        orangehrmStatus.textContent = 'Set From and To dates first.';
        orangehrmStatus.className = 'status error';
        return;
      }
      var baseUrl = (orangehrmUrl && orangehrmUrl.value) ? orangehrmUrl.value.trim() : '';
      if (!baseUrl) {
        orangehrmStatus.textContent = 'Enter OrangeHRM Base URL (e.g. https://your-instance.orangehrm.com).';
        orangehrmStatus.className = 'status error';
        return;
      }
      var token = (orangehrmToken && orangehrmToken.value) ? orangehrmToken.value.trim() : '';
      if (!token) {
        orangehrmStatus.textContent = 'Enter OrangeHRM access token (Bearer).';
        orangehrmStatus.className = 'status error';
        return;
      }
      orangehrmStatus.textContent = 'Fetching…';
      orangehrmStatus.className = 'status';
      try {
        // Backend proxy calls user's OrangeHRM base URL with user's token and from/to dates (avoids CORS)
        var qs = 'fromDate=' + encodeURIComponent(from) + '&toDate=' + encodeURIComponent(to) + '&baseUrl=' + encodeURIComponent(baseUrl);
        var res = await fetch(window.location.origin + '/api/orangehrm/leave-requests?' + qs, {
          headers: { Authorization: 'Bearer ' + token }
        });
        var data = await res.json();
        if (!res.ok) {
          orangehrmStatus.textContent = (data && (data.error || data.message)) || res.status + ' ' + res.statusText;
          orangehrmStatus.className = 'status error';
          return;
        }
        if (data && data.error) {
          orangehrmStatus.textContent = data.error;
          orangehrmStatus.className = 'status error';
          return;
        }
        var list = data.data;
        if ((!list || list.length === 0) && data.raw) {
          var r = data.raw;
          if (Array.isArray(r)) list = r;
          else if (r && Array.isArray(r.data)) list = r.data;
          else if (r && r.body && Array.isArray(r.body.data)) list = r.body.data;
        }
        var count = (list && list.length) || 0;
        lastFetchedLeaves = Array.isArray(list) ? list : [];
        orangehrmStatus.textContent = 'Fetched ' + count + ' leave request(s).' + (count ? ' Used for prediction.' : '');
        orangehrmStatus.className = 'status success';
      } catch (e) {
        orangehrmStatus.textContent = 'Request failed: ' + e.message;
        orangehrmStatus.className = 'status error';
      }
    });
  }

  if (predictBtn) {
    predictBtn.addEventListener('click', async function () {
      var from = fromDate && fromDate.value;
      var to = toDate && toDate.value;
      if (!from || !to) {
        predictStatus.textContent = 'Please set From and To dates.';
        predictStatus.className = 'status error';
        if (predictResult) predictResult.classList.add('hidden');
        return;
      }
      predictStatus.textContent = 'Calculating risk…';
      predictStatus.className = 'status';
      if (predictResult) predictResult.classList.add('hidden');
      try {
        var body = {
          fromDate: from,
          toDate: to,
          teamName: (teamName && teamName.value.trim()) ? teamName.value.trim() : 'Default',
          totalTeamMembers: parseInt((totalTeamMembers && totalTeamMembers.value) || 3, 10) || 3,
          minimumRequired: parseInt((minimumRequired && minimumRequired.value) || 1, 10) || 1,
          approvedLeavesInWindow: parseInt((approvedLeavesInWindow && approvedLeavesInWindow.value) || 0, 10) || 0,
          leaveBalance: (leaveBalance && leaveBalance.value) ? parseFloat(leaveBalance.value) : undefined
        };
        if (lastFetchedLeaves && lastFetchedLeaves.length) {
          body.existingLeaves = lastFetchedLeaves.map(function (l) {
            return {
              from: l.from,
              to: l.to,
              startDate: l.startDate,
              endDate: l.endDate,
              emp_number: l.emp_number,
              emp_id: l.emp_id,
              id: l.id,
              leave_request_id: l.leave_request_id,
              employeeName: l.employeeName,
              firstName: l.firstName,
              lastName: l.lastName,
              leave_type_name: l.leave_type_name,
              leave_amount: l.leave_amount,
              leave_type_id: l.leave_type_id,
              comments: l.comments
            };
          });
        }
        var data = await api('/predict', { method: 'POST', body: JSON.stringify(body) });
        if (data.error) {
          predictStatus.textContent = data.error;
          predictStatus.className = 'status error';
          return;
        }
        predictStatus.textContent = '';
        predictStatus.className = 'status';
        renderResult(data);
        if (predictResult) predictResult.classList.remove('hidden');
      } catch (e) {
        predictStatus.textContent = 'Prediction failed: ' + e.message;
        predictStatus.className = 'status error';
      }
    });
  }

  var chartInstances = [];

  function destroyCharts() {
    chartInstances.forEach(function (c) {
      if (c && typeof c.destroy === 'function') c.destroy();
    });
    chartInstances = [];
  }

  var orange = 'rgb(255, 123, 0)';
  var green = 'rgb(130, 188, 0)';
  var greenDark = 'rgb(90, 133, 0)';
  var riskLow = 'rgb(130, 188, 0)';
  var riskMedium = 'rgb(240, 173, 78)';
  var riskHigh = 'rgb(217, 83, 79)';

  function daysFromRange(fromStr, toStr) {
    try {
      var from = new Date(String(fromStr).substring(0, 10));
      var to = new Date(String(toStr).substring(0, 10));
      var diff = Math.round((to - from) / (1000 * 60 * 60 * 24)) + 1;
      return diff > 0 ? diff : '—';
    } catch (e) {
      return '—';
    }
  }

  function renderResult(data) {
    if (!predictResult) return;
    var level = (data.riskLevel || '').toLowerCase();
    predictResult.className = 'result-box risk-' + (level || 'low');

    var summaryEl = document.getElementById('predictResultSummary');
    var chartsEl = document.getElementById('predictResultCharts');
    if (!summaryEl || !chartsEl) return;

    var score = data.finalScore != null ? Math.round(data.finalScore) : null;
    var rec = (data.recommendation || '–').trim();
    var recClass = (rec.toLowerCase().indexOf('approve') !== -1) ? 'approve' : (rec.toLowerCase().indexOf('alternate') !== -1 || rec.toLowerCase().indexOf('reject') !== -1) ? 'alternate' : 'review';

    var html = '';

    html += '<div class="decision-dashboard">';

    html += '<div class="decision-card ' + recClass + '">';
    html += '<div class="decision-header"><span class="decision-label">AI Recommendation</span></div>';
    html += '<div class="decision-action">' + escapeHtml(rec) + '</div>';
    if (score != null) {
      html += '<div class="decision-score-wrap">';
      html += '<span class="decision-score">' + score + '</span><span class="decision-score-label">/ 100 risk score</span>';
      html += '<div class="decision-score-bar"><div class="decision-score-fill risk-' + (level || 'low') + '" style="width:' + Math.min(100, score) + '%"></div></div>';
      html += '</div>';
    }
    html += '<p class="decision-tagline">Risk-aware · Prevents disruption · Aligns with delivery</p>';
    html += '</div>';

    if (data.explanation) {
      var expl = data.explanation.trim().replace(/\n+/g, ' ').replace(/\s+/g, ' ');
      html += '<div class="explain-card"><h4>Why this recommendation</h4><p>' + escapeHtml(expl) + '</p></div>';
    }

    if (data.capacityScore != null || data.timelineScore != null || data.overlappingFeature) {
      html += '<div class="impact-cards"><h4>Impact at a glance</h4><div class="impact-grid">';
      if (data.capacityScore != null) {
        var capLevel = data.capacityScore <= 30 ? 'low' : (data.capacityScore <= 60 ? 'medium' : 'high');
        html += '<div class="impact-item"><span class="impact-label">Team capacity</span><span class="impact-value risk-' + capLevel + '">' + Math.round(data.capacityScore) + '</span><span class="impact-hint">risk</span></div>';
      }
      if (data.timelineScore != null) {
        var tlLevel = data.timelineScore <= 30 ? 'low' : (data.timelineScore <= 60 ? 'medium' : 'high');
        html += '<div class="impact-item"><span class="impact-label">Feature timeline</span><span class="impact-value risk-' + tlLevel + '">' + Math.round(data.timelineScore) + '</span><span class="impact-hint">risk</span></div>';
      }
      if (data.overlappingFeature) {
        html += '<div class="impact-item impact-feature"><span class="impact-label">Overlapping feature</span><span class="impact-value-text">' + escapeHtml(data.overlappingFeature) + '</span></div>';
      }
      html += '</div></div>';
    }

    if (data.projectImpacts && data.projectImpacts.length) {
      html += '<div class="project-impacts-card"><h4>Impact by project & delivery</h4>';
      html += '<p class="project-impacts-intro">Projects affected by leave in this period. For each project, see who is on leave and who you may consider asking to cancel leave to protect delivery.</p>';
      html += '<div class="project-impacts-list">';
      data.projectImpacts.forEach(function (p) {
        var riskClass = (p.featureRiskLevel || '').toLowerCase();
        if (riskClass.indexOf('high') !== -1) riskClass = 'high'; else if (riskClass.indexOf('medium') !== -1) riskClass = 'medium'; else riskClass = 'low';
        html += '<div class="project-impact-item">';
        html += '<div class="project-impact-header">';
        html += '<span class="project-impact-name">' + escapeHtml(p.projectName || '—') + '</span>';
        html += '<span class="project-impact-meta">' + escapeHtml(p.team || '') + (p.releaseDate ? ' · Release ' + escapeHtml(p.releaseDate) : '') + '</span>';
        html += '<span class="project-impact-risk risk-' + riskClass + '">' + escapeHtml(p.featureRiskLevel || '') + '</span>';
        html += '</div>';
        html += '<p class="project-impact-summary">' + escapeHtml(p.impactSummary || '') + '</p>';
        if (p.considerAskingToCancel && p.considerAskingToCancel.length) {
          html += '<div class="project-impact-ask"><strong>Consider asking to cancel leave:</strong> ';
          html += p.considerAskingToCancel.map(function (e) { return escapeHtml(e.display || e.emp_id || e.emp_number || '—'); }).join(', ');
          html += '</div>';
        } else {
          html += '<div class="project-impact-ask none">No assigned employees on leave in this period for this project.</div>';
        }
        html += '</div>';
      });
      html += '</div></div>';
    }

    if (data.alternateDates && data.alternateDates.length) {
      html += '<div class="alternates-card"><h4>Suggested alternative dates</h4>';
      html += '<p class="alternates-intro">Consider these periods for lower operational risk.</p><div class="alternates-list">';
      data.alternateDates.forEach(function (a) {
        var scoreStr = a.score != null ? '<span class="alt-badge">Risk ' + a.score + '</span>' : '';
        html += '<div class="alternate-item">' +
          '<span class="alt-range">' + escapeHtml(a.from) + ' – ' + escapeHtml(a.to) + '</span>' + scoreStr + '</div>';
      });
      html += '</div></div>';
    }

    if (data.policyViolations && data.policyViolations.length) {
      var unique = [];
      var seen = {};
      data.policyViolations.forEach(function (v) {
        if (!seen[v]) { seen[v] = true; unique.push(v); }
      });
      html += '<div class="policy-card"><h4>Policy & compliance</h4><ul>';
      unique.forEach(function (v) {
        html += '<li>' + escapeHtml(v) + '</li>';
      });
      html += '</ul></div>';
    }

    if (data.overlappingLeaves && data.overlappingLeaves.length) {
      html += '<div class="overlaps-card"><h4>Overlapping leave (context for decision)</h4>';
      html += '<p class="overlaps-intro">Existing requests that overlap the selected period.</p>';
      html += '<div class="overlaps-table-wrap"><table class="overlaps-table"><thead><tr>';
      html += '<th>Employee</th><th>Leave type</th><th>Date range</th><th>Days</th><th>Request ID</th>';
      html += '</tr></thead><tbody>';
      data.overlappingLeaves.forEach(function (row) {
        var employee = (row.employee || (row.emp_id || row.emp_number || '') + (row.employeeName ? ' – ' + row.employeeName : '') || row.employeeName || '—').toString().trim();
        var type = (row.leave_type_name || '—').toString();
        var fromTo = (row.from && row.to) ? row.from + ' – ' + row.to : '—';
        var amount = row.leave_amount != null && row.leave_amount !== '' ? row.leave_amount : (row.from && row.to ? daysFromRange(row.from, row.to) : '—');
        var id = (row.id || row.leave_request_id || '—').toString();
        html += '<tr><td class="emp-name">' + escapeHtml(employee) + '</td><td>' + escapeHtml(type) + '</td>';
        html += '<td class="date-range">' + escapeHtml(fromTo) + '</td><td>' + escapeHtml(String(amount)) + '</td><td class="req-id">' + escapeHtml(id) + '</td></tr>';
      });
      html += '</tbody></table></div></div>';
    }

    html += '</div>';
    summaryEl.innerHTML = html;

    destroyCharts();
    chartsEl.innerHTML = '';
    chartsEl.classList.remove('has-charts');

    if (typeof Chart === 'undefined') return;

    var finalScore = data.finalScore != null ? Number(data.finalScore) : null;
    var capScore = data.capacityScore != null ? Number(data.capacityScore) : null;
    var tlScore = data.timelineScore != null ? Number(data.timelineScore) : null;
    var alternates = data.alternateDates || [];

    if (finalScore != null || capScore != null || tlScore != null || alternates.length > 0) {
      chartsEl.classList.add('has-charts');
    }

    if (finalScore != null) {
      var gaugeWrap = document.createElement('div');
      gaugeWrap.className = 'chart-container';
      gaugeWrap.innerHTML = '<h4>Risk score gauge</h4><canvas id="chartGauge"></canvas>';
      chartsEl.appendChild(gaugeWrap);

      var gaugeCtx = document.getElementById('chartGauge');
      if (gaugeCtx) {
        var segmentColor = finalScore <= 30 ? riskLow : (finalScore <= 60 ? riskMedium : riskHigh);
        var gaugeChart = new Chart(gaugeCtx, {
          type: 'doughnut',
          data: {
            labels: ['Risk score', 'Remaining'],
            datasets: [{
              data: [finalScore, 100 - finalScore],
              backgroundColor: [segmentColor, 'rgba(0,0,0,0.06)'],
              borderWidth: 0
            }]
          },
          options: {
            circumference: 180,
            rotation: 270,
            responsive: true,
            maintainAspectRatio: true,
            plugins: {
              legend: { display: false },
              tooltip: {
                callbacks: {
                  label: function (ctx) {
                    if (ctx.dataIndex === 0) return 'Risk: ' + finalScore + '/100';
                    return null;
                  }
                }
              }
            }
          }
        });
        chartInstances.push(gaugeChart);
      }
    }

    if (capScore != null || tlScore != null || finalScore != null) {
      var breakdownWrap = document.createElement('div');
      breakdownWrap.className = 'chart-container';
      breakdownWrap.innerHTML = '<h4>Score breakdown</h4><canvas id="chartBreakdown"></canvas>';
      chartsEl.appendChild(breakdownWrap);

      var labels = [];
      var values = [];
      var colors = [];
      if (capScore != null) {
        labels.push('Capacity');
        values.push(capScore);
        colors.push(orange);
      }
      if (tlScore != null) {
        labels.push('Timeline');
        values.push(tlScore);
        colors.push(green);
      }
      if (finalScore != null) {
        labels.push('Final');
        values.push(finalScore);
        colors.push(greenDark);
      }

      var breakdownCtx = document.getElementById('chartBreakdown');
      if (breakdownCtx && values.length) {
        var breakdownChart = new Chart(breakdownCtx, {
          type: 'bar',
          data: {
            labels: labels,
            datasets: [{
              label: 'Score (0–100)',
              data: values,
              backgroundColor: colors,
              borderColor: colors.map(function (c) { return c.replace('rgb', 'rgba').replace(')', ', 0.9)'); }),
              borderWidth: 1
            }]
          },
          options: {
            indexAxis: 'y',
            responsive: true,
            maintainAspectRatio: true,
            scales: {
              x: {
                min: 0,
                max: 100,
                grid: { color: 'rgba(0,0,0,0.06)' },
                ticks: { font: { size: 11 } }
              },
              y: {
                grid: { display: false },
                ticks: { font: { size: 11 } }
              }
            },
            plugins: {
              legend: { display: false },
              tooltip: {
                callbacks: {
                  label: function (ctx) { return ctx.raw + '/100'; }
                }
              }
            }
          }
        });
        chartInstances.push(breakdownChart);
      }
    }

    if (alternates.length > 0) {
      var altWrap = document.createElement('div');
      altWrap.className = 'chart-container';
      altWrap.innerHTML = '<h4>Alternate dates (lower is better)</h4><canvas id="chartAlternates"></canvas>';
      chartsEl.appendChild(altWrap);

      var altLabels = alternates.map(function (a) {
        return a.from === a.to ? a.from : a.from + ' – ' + a.to;
      });
      var altScores = alternates.map(function (a) {
        return a.score != null ? Number(a.score) : 0;
      });
      var altColors = altScores.map(function (s) {
        return s <= 30 ? riskLow : (s <= 60 ? riskMedium : riskHigh);
      });

      var altCtx = document.getElementById('chartAlternates');
      if (altCtx) {
        var altChart = new Chart(altCtx, {
          type: 'bar',
          data: {
            labels: altLabels,
            datasets: [{
              label: 'Risk score',
              data: altScores,
              backgroundColor: altColors,
              borderWidth: 0
            }]
          },
          options: {
            responsive: true,
            maintainAspectRatio: true,
            scales: {
              y: {
                min: 0,
                max: 100,
                grid: { color: 'rgba(0,0,0,0.06)' },
                ticks: { font: { size: 11 } }
              },
              x: {
                grid: { display: false },
                ticks: { font: { size: 10 }, maxRotation: 45 }
              }
            },
            plugins: {
              legend: { display: false },
              tooltip: {
                callbacks: {
                  label: function (ctx) { return 'Score: ' + ctx.raw + '/100'; }
                }
              }
            }
          }
        });
        chartInstances.push(altChart);
      }
    }
  }

  function escapeHtml(s) {
    var div = document.createElement('div');
    div.textContent = s;
    return div.innerHTML;
  }
})();
