/* 期末急救站 · 前端逻辑 */
(function () {
  'use strict';

  var $ = function (s) { return document.querySelector(s); };
  var state = { id: null, plan: null, owner: true, quiz: null, qi: 0, score: 0 };

  /* ---------------- 工具 ---------------- */
  function toast(msg, ms) {
    var t = $('#toast');
    t.textContent = msg;
    t.classList.add('show');
    clearTimeout(t._t);
    t._t = setTimeout(function () { t.classList.remove('show'); }, ms || 2200);
  }

  function api(path, method, body) {
    return fetch(path, {
      method: method || 'GET',
      headers: body ? { 'Content-Type': 'application/json' } : {},
      body: body ? JSON.stringify(body) : undefined
    }).then(function (r) {
      return r.json().then(function (d) {
        if (!r.ok) throw new Error(d.error || '请求失败');
        return d;
      });
    });
  }

  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }

  function save(id) { try { localStorage.setItem('er_plan', id); } catch (e) {} }
  function saved() { try { return localStorage.getItem('er_plan'); } catch (e) { return null; } }

  /* ---------------- 首页表单 ---------------- */
  var DEMO = [
    '第一章 绪论与算法分析',
    '数据结构的基本概念：数据、数据元素、数据项、数据对象四者的层级关系。逻辑结构与存储结构的区别，四种基本逻辑结构：集合、线性、树形、图状。算法的五个特性：有穷性、确定性、可行性、输入、输出，缺一不可。时间复杂度与空间复杂度的定义，大 O 表示法只保留最高阶项、忽略常数。常见时间复杂度由小到大：O(1) < O(logn) < O(n) < O(nlogn) < O(n^2) < O(n^3) < O(2^n)。算法设计的要求：正确性、可读性、健壮性、效率与低存储量需求。递归式求解的展开法与主定理。',
    '',
    '第二章 线性表',
    '顺序表的定义与特点：逻辑相邻即物理相邻，支持随机存取，按下标访问 O(1)。插入和删除平均移动 n/2 个元素，时间复杂度 O(n)，这是顺序表最大的短板。链表的定义：用指针表示逻辑关系，物理上不连续。单链表、双链表、循环链表的区别，双链表为什么删除更方便。头结点的作用：统一空表和非空表的处理，方便在首元结点之前插入和删除，这是必考的简答题。单链表插入和删除的指针操作顺序，记住先连后断，否则会丢失后继结点。顺序表与链表的比较：存储密度、存取方式、插入删除效率、空间分配方式。',
    '',
    '第三章 栈与队列',
    '栈的定义：只允许在栈顶进行插入和删除的线性表，后进先出 LIFO。顺序栈的 top 指针指向栈顶元素还是栈顶下一位置，两种约定的判空判满条件不同。链栈一般不会满。栈的典型应用：括号匹配、表达式求值（中缀转后缀）、递归的实现、函数调用栈、浏览器回退。队列的定义：队尾入队、队头出队，先进先出 FIFO。循环队列的判空判满条件，为什么用 (rear+1)%MAXSIZE==front 判满，为什么要牺牲一个存储单元。双端队列的四种变体。',
    '',
    '第四章 树与二叉树（上）',
    '树的定义与基本术语：结点的度、树的度、叶子结点、分支结点、层次、深度、高度、路径长度。树的性质：结点数等于所有结点度数之和加一。二叉树的五个性质必须背熟：第 i 层最多 2^(i-1) 个结点；深度为 k 的二叉树最多 2^k -1 个结点；n0 = n2 + 1，即叶子结点数等于度为 2 的结点数加一，这个公式年年考；完全二叉树中结点 i 的左右孩子编号为 2i 和 2i+1。完全二叉树与满二叉树的区别，完全二叉树只有最后一层可以不满且靠左排列。',
    '',
    '第五章 树与二叉树（下）',
    '二叉树的遍历：先序、中序、后序、层次遍历，递归与非递归实现，非递归要用栈模拟。由先序和中序序列唯一确定一棵二叉树，由中序和后序也能确定，但由先序和后序不能确定，因为分不清左右子树。必须至少有两种遍历序列才能还原二叉树。线索二叉树的构造思想：利用空指针域存放前驱后继，中序线索化最常用。树、森林与二叉树的相互转换，孩子兄弟表示法。哈夫曼树的构造过程与带权路径长度 WPL 的计算，哈夫曼编码是前缀编码，用于数据压缩。',
    '',
    '第六章 图',
    '图的定义，有向图与无向图，完全图的边数，顶点的度、入度、出度，无向图所有顶点度数之和等于边数的两倍。连通图、连通分量、强连通图、生成树的概念。邻接矩阵与邻接表的存储结构及其适用场景：稠密图用邻接矩阵，稀疏图用邻接表，邻接矩阵的空间复杂度是 O(n^2)。图的遍历：深度优先 DFS 与广度优先 BFS，邻接矩阵实现的时间复杂度 O(n^2)，邻接表实现 O(n+e)。最小生成树：Prim 算法时间复杂度 O(n^2)，适合稠密图；Kruskal 算法 O(eloge)，适合稀疏图。最短路径：Dijkstra 算法按路径长度递增产生顶点，不能处理负权边；Floyd 算法可以处理负权边但不能有负权回路。拓扑排序与 AOV 网，关键路径与 AOE 网，最早开始时间与最迟开始时间的计算。',
    '',
    '第七章 查找',
    '顺序查找适用于无序表，平均查找长度 (n+1)/2。折半查找的前提是顺序存储且有序，判定树是一棵平衡二叉树，查找长度不超过 log2(n+1)。分块查找的思想与索引表的构造。二叉排序树的插入、删除、查找，中序遍历得到有序序列，查找效率取决于树的形态，最坏退化成链表。平衡二叉树 AVL，平衡因子的定义，四种旋转 LL、RR、LR、RL 的调整方法。B 树与 B+ 树的区别，B+ 树所有数据都在叶子结点且叶子结点用链表相连，所以范围查询更快，更适合做数据库索引。哈希表：哈希函数的构造方法（除留余数法最常用），冲突处理方法（开放定址法的线性探测、二次探测，链地址法），装填因子的定义及其对平均查找长度的影响。',
    '',
    '第八章 排序',
    '直接插入排序：时间复杂度 O(n^2)，空间 O(1)，稳定，基本有序时接近 O(n)。希尔排序：分组插入，时间复杂度与增量序列有关，不稳定。冒泡排序：稳定，可以加标志位提前结束。快速排序：平均 O(nlogn)，最坏 O(n^2)（已有序时），不稳定，枢轴的选取影响性能，空间复杂度 O(logn) 来自递归栈。简单选择排序：不稳定，O(n^2)。堆排序：建堆 O(n)，每次调整 O(logn)，总体 O(nlogn)，不稳定，空间 O(1)。归并排序：O(nlogn)，稳定，但需要 O(n) 辅助空间。基数排序：非比较排序，稳定。各种排序算法的时间复杂度、空间复杂度、稳定性对比表必考，尤其是哪些稳定哪些不稳定。',
    '',
    '第九章 课程总结与后续安排',
    '本课程回顾了线性表、树、图、查找、排序五大板块的主要内容，强调了时间复杂度分析贯穿始终。后续课程包括算法设计与分析、数据库系统概论、操作系统。期末考试题型：选择题 20 分、填空题 20 分、简答题 20 分、算法设计题 40 分。复习建议见课件最后一页。参考文献略。'
].join('\n');

  var hoursEl = $('#hours'), hoursOut = $('#hours-out');
  hoursEl.addEventListener('input', function () { hoursOut.textContent = hoursEl.value; });

  $('#level').addEventListener('click', function (e) {
    var b = e.target.closest('button');
    if (!b) return;
    [].forEach.call(this.children, function (c) { c.classList.remove('on'); });
    b.classList.add('on');
  });

  var srcEl = $('#source');
  function updateCount() {
    var n = srcEl.value.replace(/\s/g, '').length;
    $('#chars').textContent = n;
    $('#chars-tip').textContent = n === 0 ? '' : (n < 120 ? '· 还差一点，多贴点' : '· 够我分析了');
  }
  srcEl.addEventListener('input', updateCount);
  updateCount();

  $('#demo').addEventListener('click', function () {
    srcEl.value = DEMO;
    if (!$('#course').value) $('#course').value = '数据结构';
    updateCount();
    toast('已填入示例资料');
  });

  // 默认考试时间：5 天后 09:00
  (function () {
    var d = new Date();
    d.setDate(d.getDate() + 3);
    d.setHours(9, 0, 0, 0);
    var p = function (n) { return String(n).padStart(2, '0'); };
    $('#exam_at').value = d.getFullYear() + '-' + p(d.getMonth() + 1) + '-' + p(d.getDate())
      + 'T' + p(d.getHours()) + ':' + p(d.getMinutes());
  })();

  $('#form').addEventListener('submit', function (e) {
    e.preventDefault();
    var course = $('#course').value.trim();
    var source = srcEl.value.trim();

    if (!course) { toast('先填一下课程名'); return; }
    if (source.replace(/\s/g, '').length < 120) { toast('资料太短，至少贴 120 个字'); return; }

    var btn = $('#submit');
    btn.disabled = true;
    btn.querySelector('.btn-text').textContent = '正在拆解你的资料…';

    api('/api/plan', 'POST', {
      course: course,
      exam_at: $('#exam_at').value,
      hours_per_day: parseFloat(hoursEl.value),
      level: ($('#level .on') || {}).dataset ? $('#level .on').dataset.v : 'once',
      source: source
    }).then(function (d) {
      save(d.id);
      history.pushState({}, '', '/p/' + d.id);
      state.owner = true;
      render(d.id);
    }).catch(function (err) {
      toast(err.message || '生成失败，稍后再试', 3000);
    }).finally(function () {
      btn.disabled = false;
      btn.querySelector('.btn-text').textContent = '生成我的救援计划';
    });
  });

  /* ---------------- 计划页渲染 ---------------- */
  function render(id) {
    api('/api/plan/' + id).then(function (data) {
      state.id = id;
      state.plan = data.plan;
      state.owner = saved() === id;

      $('#view-home').classList.add('hidden');
      $('#view-plan').classList.remove('hidden');
      window.scrollTo(0, 0);

      var p = data.plan;

      $('#p-course').textContent = data.course;
      $('#p-level').textContent = p.level_name + ' · ' + p.hours_per_day + 'h/天';

      // 存活率环
      var off = 327 * (1 - p.survival / 100);
      requestAnimationFrame(function () {
        setTimeout(function () { $('#ring').style.strokeDashoffset = off; }, 60);
      });
      $('#survival').innerHTML = p.survival + '<span>%</span>';

      $('#verdict').textContent = p.verdict;

      $('#m-need').textContent = p.total_need_hours;
      $('#m-have').textContent = p.available_hours;
      $('#m-drop').textContent = p.drop_hours;

      // 分享条
      if (!state.owner) {
        $('#share-bar').classList.remove('hidden');
        $('#share-bar-text').textContent = '这是一份别人生成的急救计划';
        $('#checkin').classList.add('hidden');
        $('#make-card').classList.add('hidden');
        $('#quiz-card').classList.add('hidden');
      } else {
        $('#share-bar').classList.add('hidden');
        $('#checkin').classList.remove('hidden');
        $('#make-card').classList.remove('hidden');
        $('#quiz-card').classList.remove('hidden');
      }

      renderSchedule(p, data.checked_days);
      renderDrops(p.drop_list);
      renderFoot(data);
      startCountdown(data.exam_at);
      resetQuiz();

      // 分享链接给到用户
      if (state.owner) {
        var link = location.origin + '/p/' + id;
        $('#foot-stat').innerHTML = '把这条链接发到班级群，同学点开就能看到你的计划：<br>'
          + '<span style="color:#7C766F;word-break:break-all">' + esc(link) + '</span>';
      }
    }).catch(function () {
      toast('计划不存在，回到首页重新生成');
      history.pushState({}, '', '/');
      showHome();
    });
  }

  function renderSchedule(p, checked) {
    checked = checked || [];
    var box = $('#schedule');
    box.innerHTML = '';
    p.schedule.forEach(function (d, i) {
      var div = document.createElement('div');
      div.className = 'day' + (i === 0 ? ' today open' : '');
      var tasks = d.blocks.map(function (b) {
        return '<div class="task">'
          + '<div class="task-time">' + b.minutes + '′</div>'
          + '<div class="task-main">'
          + '<div class="task-title">' + esc(b.title) + '</div>'
          + '<div class="task-why">' + esc(b.why || '') + '</div>'
          + '</div></div>';
      }).join('') || '<div class="task"><div class="task-main"><div class="task-why">今天没有任务，休息。</div></div></div>';

      var done = checked.indexOf(d.day) >= 0 ? ' ✓' : '';
      div.innerHTML =
        '<div class="day-head">'
        + '<div class="day-no">' + d.day + '</div>'
        + '<div class="day-main"><div class="day-name">' + esc(d.label) + done + '</div>'
        + '<div class="day-date">' + d.date + ' ' + d.weekday + '</div></div>'
        + '<div class="day-min">' + d.minutes + ' 分钟</div>'
        + '</div>'
        + '<div class="day-body">' + tasks + '</div>';

      div.querySelector('.day-head').addEventListener('click', function () {
        div.classList.toggle('open');
      });
      box.appendChild(div);
    });
  }

  function renderDrops(list) {
    var box = $('#drops');
    if (!list || !list.length) {
      box.innerHTML = '<div class="drop"><div class="drop-main">'
        + '<div class="drop-title" style="text-decoration:none;color:#7C766F">'
        + '这次没有要放弃的——时间够，全看。</div></div></div>';
      return;
    }
    var show = list.slice(0, 6);
    var rest = list.slice(6);
    box.innerHTML = show.map(function (d) {
      return '<div class="drop"><div class="drop-mark">✕</div><div class="drop-main">'
        + '<div class="drop-title">' + esc(d.title) + '</div>'
        + '<div class="drop-why">' + esc(d.reason) + '</div>'
        + '</div></div>';
    }).join('');
    if (rest.length) {
      var more = document.createElement('div');
      more.className = 'drop-more';
      more.textContent = '还有 ' + rest.length + ' 块，点开看';
      more.addEventListener('click', function () {
        more.remove();
        box.insertAdjacentHTML('beforeend', rest.map(function (d) {
          return '<div class="drop"><div class="drop-mark">✕</div><div class="drop-main">'
            + '<div class="drop-title">' + esc(d.title) + '</div>'
            + '<div class="drop-why">' + esc(d.reason) + '</div>'
            + '</div></div>';
        }).join(''));
      });
      box.appendChild(more);
    }
  }

  function renderFoot(data) {
    if (!state.owner) {
      $('#foot-stat').innerHTML = '贴一段你的资料，30 秒生成同样的东西<br>'
        + '<a href="/" style="color:#DF453A;font-weight:700;text-decoration:none">'
        + '→ 生成我的急救计划</a>';
      return;
    }
    var acc = data.answered ? (' · 已答 ' + data.answered + ' 题，正确 ' + data.correct + ' 题') : '';
    $('#foot-stat').textContent = '你的答题记录保存在本地服务上' + acc;
  }

  /* ---------------- 倒计时 ---------------- */
  var cdTimer = null;
  function startCountdown(examAt) {
    clearInterval(cdTimer);
    var exam = new Date(examAt).getTime();

    function tick() {
      var left = exam - Date.now();
      if (isNaN(exam)) { $('#cd-num').textContent = '--'; return; }
      if (left <= 0) {
        $('#cd-num').innerHTML = '开考<small>了</small>';
        $('#cd-label').textContent = '现在只能靠蒙';
        return;
      }
      var d = Math.floor(left / 86400000);
      var h = Math.floor(left % 86400000 / 3600000);
      var m = Math.floor(left % 3600000 / 60000);
      var el = $('#cd-num');
      if (d >= 1) {
        el.innerHTML = d + '<small>天</small>' + h + '<small>小时</small>';
      } else {
        el.innerHTML = h + '<small>小时</small>' + m + '<small>分</small>';
      }
      el.classList.toggle('urgent', left < 36 * 3600000);
      $('#cd-label').textContent = d >= 1 ? '距离考试 · 还剩 ' + d + ' 天' : '距离考试 · 不到一天';
    }
    tick();
    cdTimer = setInterval(tick, 30000);
  }

  /* ---------------- 测验 ---------------- */
  function resetQuiz() {
    state.quiz = null; state.qi = 0; state.score = 0;
    $('#quiz-body').innerHTML =
      '<p class="quiz-intro">做完这 3 题，我才知道你今天是真学会了还是眼睛学会了。</p>'
      + '<button class="btn primary" id="quiz-start">开始今天的 3 题</button>';
    bindQuizStart();
  }

  function bindQuizStart() {
    var b = $('#quiz-start');
    if (!b) return;
    b.addEventListener('click', function () {
      b.disabled = true;
      b.textContent = '出题中…';
      api('/api/plan/' + state.id + '/quiz?day=1').then(function (d) {
        state.quiz = d.questions;
        state.qi = 0; state.score = 0;
        paintQuestion();
      }).catch(function () {
        toast('出题失败，稍后再试');
        b.disabled = false;
        b.textContent = '再试一次';
      });
    });
  }
  bindQuizStart();

  function paintQuestion() {
    var q = state.quiz[state.qi];
    var body = $('#quiz-body');
    var html = '<div class="q-progress">第 ' + (state.qi + 1) + ' / ' + state.quiz.length + ' 题</div>';
    html += '<div class="q-text">' + esc(q.q).replace(/____/g, '<u>　　</u>') + '</div>';
    q.options.forEach(function (o, i) {
      html += '<button class="q-opt" data-i="' + i + '">' + esc(o) + '</button>';
    });
    body.innerHTML = html;

    [].forEach.call(body.querySelectorAll('.q-opt'), function (btn) {
      btn.addEventListener('click', function () {
        var chosen = parseInt(btn.dataset.i, 10);
        [].forEach.call(body.querySelectorAll('.q-opt'), function (b) { b.disabled = true; });

        api('/api/plan/' + state.id + '/answer', 'POST', {
          day: 1, index: state.qi, chosen: chosen
        }).then(function (r) {
          [].forEach.call(body.querySelectorAll('.q-opt'), function (b, i) {
            if (i === r.answer) b.classList.add('right');
            else if (i === chosen) b.classList.add('wrong');
            else b.classList.add('dim');
          });
          if (r.correct) state.score++;

          var fb = document.createElement('div');
          fb.className = 'q-feedback ' + (r.correct ? 'ok' : 'no');
          fb.textContent = r.correct
            ? '对了。' + (r.from ? '（' + r.from + '）' : '')
            : '答案是「' + r.answer_text + '」。' + (r.from ? '出自：' + r.from : '回去再看一眼。');
          body.appendChild(fb);

          var next = document.createElement('button');
          next.className = 'btn primary';
          next.style.marginTop = '4px';
          next.textContent = state.qi + 1 < state.quiz.length ? '下一题' : '看结果';
          next.addEventListener('click', function () {
            state.qi++;
            if (state.qi < state.quiz.length) paintQuestion();
            else paintResult();
          });
          body.appendChild(next);
        }).catch(function () {
          toast('提交失败');
          [].forEach.call(body.querySelectorAll('.q-opt'), function (b) { b.disabled = false; });
        });
      });
    });
  }

  function paintResult() {
    var total = state.quiz.length;
    var s = state.score;
    var words = s === total ? '稳了，今天这一块可以放过自己。'
      : s >= total - 1 ? '基本会了，错的那题明天开头补一下。'
      : s >= 1 ? '记住了一半，明天先回看错的那两块。'
      : '这一块还没进脑子，明天把它排到第一个。';

    $('#quiz-body').innerHTML =
      '<div class="q-result">'
      + '<div class="q-score">' + s + '<small> / ' + total + '</small></div>'
      + '<div class="q-word">' + words + '</div>'
      + '<button class="btn primary" id="quiz-again">再来一轮</button>'
      + '</div>';
    $('#quiz-again').addEventListener('click', function () {
      state.qi = 0; state.score = 0;
      paintQuestion();
    });
  }

  /* ---------------- 打卡 / 返回 ---------------- */
  $('#checkin').addEventListener('click', function () {
    api('/api/plan/' + state.id + '/checkin', 'POST', { day: 1 }).then(function (d) {
      this.classList.add('done');
      this.textContent = '今天已打卡 ✓';
      toast('打卡成功，明天见');
      var name = document.querySelector('.day.today .day-name');
      if (name && name.textContent.indexOf('✓') < 0) name.textContent += ' ✓';
    }.bind(this)).catch(function () { toast('打卡失败'); });
  });

  $('#back').addEventListener('click', function () {
    history.pushState({}, '', '/');
    showHome();
  });
  $('#make-mine').addEventListener('click', function () {
    history.pushState({}, '', '/');
    showHome();
  });

  function showHome() {
    clearInterval(cdTimer);
    $('#view-plan').classList.add('hidden');
    $('#view-home').classList.remove('hidden');
    window.scrollTo(0, 0);
    loadStats();
  }

  /* ---------------- 战绩卡 ---------------- */
  $('#make-card').addEventListener('click', function () {
    var p = state.plan;
    var w = 750, h = 1000;
    var c = document.createElement('canvas');
    c.width = w; c.height = h;
    var g = c.getContext('2d');

    // 背景
    g.fillStyle = '#FBF8F3'; g.fillRect(0, 0, w, h);
    // 顶部色块
    g.fillStyle = '#DF453A'; g.fillRect(0, 0, w, 12);

    g.fillStyle = '#17161A';
    g.font = '700 30px -apple-system, "PingFang SC", sans-serif';
    g.fillText('期末急救站', 60, 96);
    g.font = '400 22px -apple-system, "PingFang SC", sans-serif';
    g.fillStyle = '#7C766F';
    g.fillText('Exam Rescue Report', 60, 130);

    // 课程
    g.fillStyle = '#17161A';
    g.font = '800 62px -apple-system, "PingFang SC", sans-serif';
    var course = p.course.length > 8 ? p.course.slice(0, 8) + '…' : p.course;
    g.fillText(course, 60, 240);

    // 存活率
    g.fillStyle = '#DF453A';
    g.font = '800 150px -apple-system, "PingFang SC", sans-serif';
    g.fillText(p.survival + '%', 60, 400);
    g.fillStyle = '#7C766F';
    g.font = '400 26px -apple-system, "PingFang SC", sans-serif';
    g.fillText('我的期末存活概率', 64, 442);

    // 分栏数据
    var rows = [
      ['要复习的量', p.total_need_hours + ' 小时'],
      ['实际能挤出', p.available_hours + ' 小时'],
      ['果断放弃', p.drop_hours + ' 小时'],
      ['考试倒计时', p.days + ' 天']
    ];
    var y = 530;
    g.strokeStyle = '#EAE3D8'; g.lineWidth = 2;
    rows.forEach(function (r, i) {
      g.beginPath(); g.moveTo(60, y - 40); g.lineTo(w - 60, y - 40); g.stroke();
      g.fillStyle = '#7C766F';
      g.font = '400 26px -apple-system, "PingFang SC", sans-serif';
      g.fillText(r[0], 60, y);
      g.fillStyle = '#17161A';
      g.font = '700 30px -apple-system, "PingFang SC", sans-serif';
      g.textAlign = 'right';
      g.fillText(r[1], w - 60, y);
      g.textAlign = 'left';
      y += 78;
    });

    // 一句话（最多两行，超出截断，别压到页脚）
    g.fillStyle = '#17161A';
    g.font = '600 25px -apple-system, "PingFang SC", sans-serif';
    var brief = '「' + p.verdict + '」';
    if (brief.length > 54) brief = brief.slice(0, 53) + '…」';
    wrapText(g, brief, 60, 852, w - 120, 40, 2);

    g.fillStyle = '#B0A99F';
    g.font = '400 22px -apple-system, "PingFang SC", sans-serif';
    g.fillText('/p/' + state.id + '  ·  别复习完，先救回来', 60, 960);

    c.toBlob(function (blob) {
      var url = URL.createObjectURL(blob);
      var a = document.createElement('a');
      a.href = url;
      a.download = '期末急救_' + p.course + '.png';
      a.click();
      setTimeout(function () { URL.revokeObjectURL(url); }, 3000);
      toast('战绩卡已保存，发群里吧');
    });
  });

  function wrapText(g, text, x, y, maxW, lineH, maxLines) {
    maxLines = maxLines || 99;
    var line = '', drawn = 0;
    var NO_LINE_START = '，。、；：！？）」』%';
    for (var i = 0; i < text.length; i++) {
      var test = line + text[i];
      if (NO_LINE_START.indexOf(text[i]) >= 0 && line) {
        line = test;                    // 标点不放行首，允许轻微出格
        continue;
      }
      if (g.measureText(test).width > maxW && line) {
        drawn++;
        if (drawn >= maxLines) {
          g.fillText(line.slice(0, -1) + '…', x, y);
          return;
        }
        g.fillText(line, x, y);
        line = text[i];
        y += lineH;
      } else {
        line = test;
      }
    }
    if (line) g.fillText(line, x, y);
  }

  /* ---------------- 统计 ---------------- */
  function loadStats() {
    api('/api/stats').then(function (s) {
      if (!s.plans) { $('#stats-line').textContent = '还没有人开始。你来做第一个。'; return; }
      $('#stats-line').textContent = '已有 ' + s.plans + ' 份急救计划被生成 · '
        + s.active_users + ' 人做了测验 · 累计答题 ' + s.answers + ' 次';
    }).catch(function () {});
  }

  /* ---------------- 路由 ---------------- */
  function route() {
    var m = location.pathname.match(/^\/p\/([a-z0-9]{4,16})$/);
    if (m) render(m[1]);
    else showHome();
  }
  window.addEventListener('popstate', route);
  route();
})();