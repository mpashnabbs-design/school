/**
 * Phaser 3 quiz game — questions from approved textbook PDF only.
 */
(function () {
    var cfg = window.SCHOOL_AI_GAME;
    if (!cfg || typeof Phaser === 'undefined') {
        var fb = document.getElementById('game-fallback');
        if (fb) fb.classList.remove('hidden');
        return;
    }

    var questions = [];
    var currentIndex = 0;
    var answers = {};
    var inputEl = null;
    var questionText = null;
    var progressText = null;
    var themeColors = {
        quiz: { bg: 0x4f46e5, accent: 0xfbbf24 },
        market: { bg: 0x059669, accent: 0xfde68a },
        space: { bg: 0x1e1b4b, accent: 0x38bdf8 },
    };
    var colors = themeColors[cfg.theme] || themeColors.quiz;

    function getCookie(name) {
        var v = document.cookie.match('(^|;)\\s*' + name + '\\s*=\\s*([^;]+)');
        return v ? v.pop() : '';
    }

    function fetchQuestions(callback) {
        fetch(cfg.playUrl, { credentials: 'same-origin', headers: { Accept: 'application/json' } })
            .then(function (r) {
                if (!r.ok) throw new Error('load failed');
                return r.json();
            })
            .then(function (data) {
                questions = data.questions || [];
                callback();
            })
            .catch(function () {
                var fb = document.getElementById('game-fallback');
                if (fb) fb.classList.remove('hidden');
            });
    }

    function submitAnswers(scene) {
        fetch(cfg.submitUrl, {
            method: 'POST',
            credentials: 'same-origin',
            headers: {
                'Content-Type': 'application/json',
                Accept: 'application/json',
                'X-CSRFToken': getCookie('csrftoken'),
            },
            body: JSON.stringify({ answers: answers }),
        })
            .then(function (r) { return r.json(); })
            .then(function (data) { showResult(scene, data); })
            .catch(function () { showResult(scene, { score: 0, correct_count: 0, total_questions: questions.length }); });
    }

    function showResult(scene, data) {
        if (inputEl) inputEl.style.display = 'none';
        scene.add.text(400, 220, 'پایان!', { fontFamily: 'Tahoma', fontSize: '32px', color: '#fff' }).setOrigin(0.5);
        scene.add.text(400, 280, 'امتیاز: ' + (data.score || 0) + '%', { fontFamily: 'Tahoma', fontSize: '28px', color: '#fbbf24' }).setOrigin(0.5);
        scene.add.text(400, 330, (data.correct_count || 0) + ' از ' + (data.total_questions || questions.length) + ' درست', { fontFamily: 'Tahoma', fontSize: '20px', color: '#e2e8f0' }).setOrigin(0.5);
    }

    function showQuestion(scene) {
        if (currentIndex >= questions.length) {
            submitAnswers(scene);
            return;
        }
        var q = questions[currentIndex];
        if (questionText) questionText.setText(q.text);
        if (progressText) progressText.setText('سوال ' + (currentIndex + 1) + ' از ' + questions.length);
        if (inputEl) {
            inputEl.value = '';
            inputEl.focus();
        }
    }

    var QuizScene = new Phaser.Class({
        Extends: Phaser.Scene,
        initialize: function QuizScene() {
            Phaser.Scene.call(this, { key: 'QuizScene' });
        },
        create: function () {
            var self = this;
            this.cameras.main.setBackgroundColor(colors.bg);
            this.add.text(400, 40, cfg.title, { fontFamily: 'Tahoma', fontSize: '22px', color: '#fff', wordWrap: { width: 700 } }).setOrigin(0.5);
            progressText = this.add.text(400, 80, '', { fontFamily: 'Tahoma', fontSize: '16px', color: '#cbd5e1' }).setOrigin(0.5);
            questionText = this.add.text(400, 160, '', { fontFamily: 'Tahoma', fontSize: '18px', color: '#f8fafc', align: 'center', wordWrap: { width: 680 } }).setOrigin(0.5);

            var dom = this.add.dom(400, 280).createFromHTML(
                '<input type="text" id="quiz-answer" placeholder="پاسخ را بنویسید..." ' +
                'style="width:320px;padding:12px;border-radius:8px;border:2px solid #fbbf24;font-size:18px;text-align:center;direction:rtl;" />'
            );
            inputEl = document.getElementById('quiz-answer');

            var btn = this.add.text(400, 360, 'ثبت پاسخ ▶', { fontFamily: 'Tahoma', fontSize: '20px', color: '#1e1b4b', backgroundColor: '#fbbf24', padding: { x: 16, y: 8 } })
                .setOrigin(0.5)
                .setInteractive({ useHandCursor: true });
            btn.on('pointerdown', function () {
                var q = questions[currentIndex];
                if (!q || !inputEl) return;
                answers[String(q.id)] = inputEl.value.trim();
                currentIndex += 1;
                showQuestion(self);
            });

            if (inputEl) {
                inputEl.addEventListener('keydown', function (e) {
                    if (e.key === 'Enter') btn.emit('pointerdown');
                });
            }

            showQuestion(this);
        },
    });

    fetchQuestions(function () {
        if (!questions.length) {
            var fb = document.getElementById('game-fallback');
            if (fb) {
                fb.querySelector('span').textContent = 'سوالی در این بازی نیست.';
                fb.classList.remove('hidden');
            }
            return;
        }
        new Phaser.Game({
            type: Phaser.AUTO,
            width: 800,
            height: 480,
            parent: 'game-canvas',
            scene: QuizScene,
            dom: { createContainer: true },
            scale: { mode: Phaser.Scale.FIT, autoCenter: Phaser.Scale.CENTER_BOTH },
        });
    });
})();
