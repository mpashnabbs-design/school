/**
 * School-Ai game — HTML UI (fix input), themed characters, AI hint.
 */
(function () {
    var cfg = window.SCHOOL_AI_GAME;
    if (!cfg) return;

    var themes = {
        quiz: {
            cls: 'theme-quiz',
            name: 'آقای ریاضی',
            greet: 'سلام! بیا با هم این مسئله را حل کنیم.',
        },
        market: {
            cls: 'theme-market',
            name: 'فروشنده بازار',
            greet: 'به بازار ریاضی خوش آمدی! حساب را درست کن.',
        },
        space: {
            cls: 'theme-space',
            name: 'ربات فضایی',
            greet: 'ماموریت شروع شد! هر سوال یک سیاره است.',
        },
    };
    var themeKey = (cfg.theme || 'quiz').toLowerCase();
    if (!themes[themeKey]) themeKey = 'quiz';
    var theme = themes[themeKey];

    var questions = [];
    var index = 0;
    var answers = {};
    var hintsUsed = {};
    var hintCount = 0;

    var el = {
        root: document.getElementById('game-root'),
        char: document.getElementById('game-char'),
        charName: document.getElementById('game-char-name'),
        charMsg: document.getElementById('game-char-msg'),
        progress: document.getElementById('game-progress'),
        progressBar: document.getElementById('game-progress-bar'),
        question: document.getElementById('game-question'),
        topic: document.getElementById('game-topic'),
        input: document.getElementById('game-answer'),
        btnNext: document.getElementById('game-btn-next'),
        btnHint: document.getElementById('game-btn-hint'),
        hintBox: document.getElementById('game-hint-box'),
        hintText: document.getElementById('game-hint-text'),
        figure: document.getElementById('game-figure'),
        figureImg: document.getElementById('game-figure-img'),
        result: document.getElementById('game-result'),
        play: document.getElementById('game-play'),
        error: document.getElementById('game-error'),
    };

    function getCookie(name) {
        var v = document.cookie.match('(^|;)\\s*' + name + '\\s*=\\s*([^;]+)');
        return v ? v.pop() : '';
    }

    function showError(msg) {
        if (el.error) {
            el.error.textContent = msg;
            el.error.classList.remove('hidden');
        }
    }

    function setCharMsg(msg) {
        if (el.charMsg) el.charMsg.textContent = msg;
    }

    function currentQ() {
        return questions[index];
    }

    function renderQuestion() {
        var q = currentQ();
        if (!q) return;
        var n = index + 1;
        var total = questions.length;
        if (el.progress) el.progress.textContent = 'سوال ' + n + ' از ' + total;
        if (el.progressBar) el.progressBar.value = Math.round((n - 1) / total * 100);
        if (el.question) el.question.textContent = q.text;
        if (el.topic) el.topic.textContent = q.topic || 'ریاضی';
        if (el.figure && el.figureImg) {
            if (q.figure_url) {
                el.figureImg.src = q.figure_url;
                el.figure.classList.remove('hidden');
            } else {
                el.figureImg.removeAttribute('src');
                el.figure.classList.add('hidden');
            }
        }
        if (el.input) {
            el.input.value = answers[String(q.id)] || '';
            el.input.focus();
        }
        if (el.hintBox) el.hintBox.classList.add('hidden');
        setCharMsg(theme.greet);
    }

    function requireAnswer() {
        var val = (el.input && el.input.value || '').trim();
        if (!val) {
            setCharMsg('اول جواب را بنویس — بدون پاسخ نمی‌توانی بروی مرحله بعد!');
            if (el.input) {
                el.input.classList.add('input-error');
                el.input.focus();
            }
            return null;
        }
        if (el.input) el.input.classList.remove('input-error');
        return val;
    }

    function onNext() {
        var q = currentQ();
        if (!q) return;
        var val = requireAnswer();
        if (val === null) return;
        answers[String(q.id)] = val;
        index += 1;
        if (index >= questions.length) {
            submitGame();
        } else {
            renderQuestion();
        }
    }

    function onHint() {
        var q = currentQ();
        if (!q || !cfg.hintUrl) return;
        var attempt = (el.input && el.input.value || '').trim();
        if (el.btnHint) el.btnHint.disabled = true;
        setCharMsg('دارم فکر می‌کنم چطور کمکت کنم…');
        fetch(cfg.hintUrl, {
            method: 'POST',
            credentials: 'same-origin',
            headers: {
                'Content-Type': 'application/json',
                'X-CSRFToken': getCookie('csrftoken'),
            },
            body: JSON.stringify({
                question_id: q.id,
                student_attempt: attempt,
            }),
        })
            .then(function (r) { return r.json(); })
            .then(function (data) {
                hintCount += 1;
                hintsUsed[String(q.id)] = (hintsUsed[String(q.id)] || 0) + 1;
                if (el.hintText) el.hintText.textContent = data.hint || 'دوباره سوال را بخوان.';
                if (el.hintBox) el.hintBox.classList.remove('hidden');
                setCharMsg(theme.name + ': ' + (data.hint || '').slice(0, 80) + '…');
            })
            .catch(function () {
                setCharMsg('الان راهنمایی در دسترس نیست — خودت امتحان کن!');
            })
            .finally(function () {
                if (el.btnHint) el.btnHint.disabled = false;
            });
    }

    function showReport(data) {
        if (el.play) el.play.classList.add('hidden');
        if (el.result) el.result.classList.remove('hidden');
        if (el.progressBar) el.progressBar.value = 100;

        var scoreEl = document.getElementById('report-score');
        var summaryEl = document.getElementById('report-summary');
        var tbody = document.getElementById('report-rows');

        if (scoreEl) scoreEl.textContent = (data.score || 0) + '%';
        if (summaryEl) {
            summaryEl.textContent =
                (data.correct_count || 0) + ' درست از ' + (data.total_questions || 0) +
                ' — راهنمایی AI: ' + (data.hints_total || hintCount) + ' بار';
        }
        if (tbody && data.results) {
            tbody.innerHTML = '';
            data.results.forEach(function (row, i) {
                var tr = document.createElement('tr');
                if (row.correct) tr.className = 'bg-green-50';
                else tr.className = 'bg-red-50';
                tr.innerHTML =
                    '<td>' + (i + 1) + '</td>' +
                    '<td class="max-w-xs">' + escapeHtml(row.question_text || '') + '</td>' +
                    '<td>' + escapeHtml(row.given || '—') + '</td>' +
                    '<td>' + (row.correct ? '✓' : escapeHtml(row.expected || '—')) + '</td>' +
                    '<td>' + (row.hints_used || 0) + '</td>';
                tbody.appendChild(tr);
            });
        }
        setCharMsg('عالی! گزارشت آماده است.');
    }

    function escapeHtml(s) {
        var d = document.createElement('div');
        d.textContent = s;
        return d.innerHTML;
    }

    function submitGame() {
        setCharMsg('در حال ثبت نتایج…');
        if (el.btnNext) el.btnNext.disabled = true;
        fetch(cfg.submitUrl, {
            method: 'POST',
            credentials: 'same-origin',
            headers: {
                'Content-Type': 'application/json',
                'X-CSRFToken': getCookie('csrftoken'),
            },
            body: JSON.stringify({ answers: answers, hints_used: hintsUsed }),
        })
            .then(function (r) { return r.json(); })
            .then(showReport)
            .catch(function () { showError('ثبت نتیجه ناموفق بود.'); });
    }

    function init() {
        if (el.root) {
            el.root.classList.add(theme.cls);
        }
        if (el.char && cfg.chars) {
            el.char.src = cfg.chars[themeKey] || cfg.chars.quiz || '';
            el.char.alt = theme.name;
        }
        if (el.charName) el.charName.textContent = theme.name;
        setCharMsg(theme.greet);

        if (el.btnNext) el.btnNext.addEventListener('click', onNext);
        if (el.btnHint) el.btnHint.addEventListener('click', onHint);
        if (el.input) {
            el.input.addEventListener('keydown', function (e) {
                if (e.key === 'Enter') {
                    e.preventDefault();
                    onNext();
                }
            });
        }

        fetch(cfg.playUrl, { credentials: 'same-origin', headers: { Accept: 'application/json' } })
            .then(function (r) {
                if (!r.ok) throw new Error('load');
                return r.json();
            })
            .then(function (data) {
                questions = data.questions || [];
                if (!questions.length) {
                    showError('سوالی در این بازی نیست.');
                    return;
                }
                renderQuestion();
            })
            .catch(function () { showError('بارگذاری بازی ناموفق بود.'); });
    }

    init();
})();
