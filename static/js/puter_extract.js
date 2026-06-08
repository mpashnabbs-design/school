/**
 * Puter.js browser extraction — no server API key.
 */
(function () {
    var cfg = window.SCHOOL_AI_PUTER;
    if (!cfg || typeof puter === 'undefined') {
        setError('Puter.js بارگذاری نشد — اتصال اینترنت را بررسی کنید.');
        return;
    }

    var statusEl = document.getElementById('puter-status');
    var progressEl = document.getElementById('puter-progress');
    var errorEl = document.getElementById('puter-error');

    function setStatus(msg, pct) {
        if (statusEl) statusEl.textContent = msg;
        if (progressEl && typeof pct === 'number') progressEl.value = pct;
    }

    function setError(msg) {
        if (errorEl) {
            errorEl.classList.remove('hidden');
            errorEl.querySelector('span').textContent = msg;
        }
        setStatus(msg, 0);
    }

    function getCookie(name) {
        var v = document.cookie.match('(^|;)\\s*' + name + '\\s*=\\s*([^;]+)');
        return v ? v.pop() : '';
    }

    function extractText(response) {
        if (!response) return '';
        if (typeof response === 'string') return response;
        var msg = response.message || response;
        if (typeof msg === 'string') return msg;
        var content = msg.content;
        if (typeof content === 'string') return content;
        if (Array.isArray(content) && content[0]) {
            return content[0].text || content[0].content || String(content[0]);
        }
        if (content && content.text) return content.text;
        try {
            return JSON.stringify(response);
        } catch (e) {
            return String(response);
        }
    }

    function parseJson(raw) {
        var s = (raw || '').trim();
        s = s.replace(/^```(?:json)?\s*/i, '').replace(/\s*```$/i, '');
        try {
            return JSON.parse(s);
        } catch (e) {
            var m = s.match(/\[[\s\S]*\]/);
            if (m) return JSON.parse(m[0]);
            throw new Error('پاسخ AI JSON معتبر نبود');
        }
    }

    async function puterChat(system, user, model) {
        var message = 'System:\n' + system + '\n\n---\n\n' + user;
        var response = await puter.ai.chat(message, { model: model || cfg.config.model });
        return extractText(response);
    }

    function normalizeCandidate(raw) {
        if (!raw || typeof raw !== 'object') return null;
        var text = String(raw.text || raw.question || '').trim();
        var answer = String(raw.answer || raw.a || '').trim();
        if (!text || !answer) return null;
        return {
            text: text,
            answer: answer,
            difficulty: raw.difficulty || cfg.config.target_difficulty,
            topic: raw.topic || 'ریاضی',
        };
    }

    function validateRows(rows, candidates) {
        var approved = [];
        var rejected = [];
        if (!Array.isArray(rows)) rows = [];
        for (var i = 0; i < rows.length; i++) {
            var row = rows[i];
            var base = candidates[i] || {};
            if (!row || typeof row !== 'object') {
                if (base.text) rejected.push({ text: base.text, answer: base.answer, reason: 'فرمت نامعتبر' });
                continue;
            }
            var ok = row.approved === true || row.approved === 'true';
            var item = {
                text: String(row.text || base.text || '').trim(),
                answer: String(row.answer || base.answer || '').trim(),
                difficulty: row.difficulty || base.difficulty || cfg.config.target_difficulty,
                topic: String(row.topic || base.topic || 'ریاضی').trim(),
                ai_verified: ok,
                validation_note: String(row.reason || row.note || '').trim(),
            };
            if (ok && item.text && item.answer) {
                approved.push(item);
            } else if (base.text) {
                rejected.push({
                    text: base.text,
                    answer: base.answer,
                    reason: item.validation_note || 'رد شده',
                });
            }
        }
        if (!approved.length && !rejected.length && candidates.length) {
            return { approved: candidates.map(function (c) {
                c.ai_verified = false;
                return c;
            }), rejected: [] };
        }
        return { approved: approved, rejected: rejected };
    }

    async function postResult(payload) {
        var res = await fetch(cfg.saveUrl, {
            method: 'POST',
            credentials: 'same-origin',
            headers: {
                'Content-Type': 'application/json',
                'X-CSRFToken': getCookie('csrftoken'),
            },
            body: JSON.stringify(payload),
        });
        return res.json();
    }

    async function run() {
        var c = cfg.config;
        try {
            setStatus('خواندن PDF انجام شد — استخراج سوالات با Claude…', 15);
            var raw1 = await puterChat(c.extract_system, c.extract_prompt, c.model);
            var questions = parseJson(raw1);
            if (!Array.isArray(questions)) questions = [];

            var normalized = questions.map(normalizeCandidate).filter(Boolean);
            if (!normalized.length && c.retry_prompt) {
                setStatus('تلاش دوم (حالت سخت‌گیر)…', 35);
                var raw2 = await puterChat(c.retry_system, c.retry_prompt, c.model);
                questions = parseJson(raw2);
                if (Array.isArray(questions)) {
                    normalized = questions.map(normalizeCandidate).filter(Boolean);
                }
            }

            if (!normalized.length) {
                await postResult({ error: 'AI سوالی از PDF نساخت.' });
                setError('AI سوالی نساخت — PDF یا سختی را بررسی کنید.');
                setTimeout(function () { window.location.href = cfg.detailUrl; }, 3000);
                return;
            }

            var approved = normalized.map(function (q) {
                q.ai_verified = false;
                return q;
            });
            var rejected = [];

            if (c.validation_enabled) {
                setStatus('اعتبارسنج AI (مرحله ۲)…', 60);
                var tpl = c.validate_prompt_template.replace('__CANDIDATES__', JSON.stringify(normalized));
                var rawV = await puterChat(c.validate_system, tpl, c.model);
                var rows = parseJson(rawV);
                var vr = validateRows(rows, normalized);
                approved = vr.approved;
                rejected = vr.rejected;
            }

            if (!approved.length && rejected.length) {
                setStatus('اعتبارسنج همه را رد کرد — ذخیره برای بررسی دستی…', 75);
                approved = rejected.map(function (r) {
                    return {
                        text: r.text,
                        answer: r.answer,
                        difficulty: r.difficulty || cfg.config.target_difficulty,
                        topic: r.topic || 'ریاضی',
                        ai_verified: false,
                        validation_note: r.reason || 'رد اعتبارسنج — بررسی دستی',
                    };
                });
            }

            if (!approved.length) {
                var sample = (rejected[0] && rejected[0].reason) || '';
                await postResult({ error: 'همه سوالات رد شدند. ' + sample });
                setError('همه سوالات رد شدند.');
                setTimeout(function () { window.location.href = cfg.detailUrl; }, 4000);
                return;
            }

            setStatus('ذخیره سوالات…', 90);
            var result = await postResult({ approved: approved, rejected: rejected });
            if (result.ok) {
                setStatus('تمام — ' + result.count + ' سوال ذخیره شد. انتقال…', 100);
                window.location.href = result.redirect || cfg.detailUrl;
            } else {
                setError(result.error || 'خطا در ذخیره');
                if (result.redirect) setTimeout(function () { window.location.href = result.redirect; }, 3000);
            }
        } catch (err) {
            var msg = err && err.message ? err.message : String(err);
            try {
                await postResult({ error: msg });
            } catch (e) { /* ignore */ }
            setError(msg);
            setTimeout(function () { window.location.href = cfg.detailUrl; }, 4000);
        }
    }

    run();
})();
