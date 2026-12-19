(function () {
"use strict";
if (window.__wxReaderPageInstalled) return;

// --------------------------- 基础支持 ---------------------------

/**
 * 在元素上模拟鼠标按下事件
 * @param {string|HTMLElement} selector
 */
function pressMouseKey(selector) {
    let element = (selector instanceof HTMLElement) ? selector : document.querySelector(selector);
    if (element) {
        let clickEvent = document.createEvent('MouseEvent');
        clickEvent.initMouseEvent(
            'click',
            false,
            false,
            window,
            0,
            0,
            0,
            0,
            0,
            false,
            false,
            false,
            false,
            0,
            null
        );
        element.dispatchEvent(clickEvent);
        return true;
    }
    return false;
}

/**
 * 模拟发送键盘事件
 * @param {number} key_code
 */
function fireKeyEvent(key_code) {
    const ke = new KeyboardEvent('keydown', {
        bubbles: true, cancelable: true, keyCode: key_code
    });
    document.body.dispatchEvent(ke);
}

// --------------------------- 切换主题 ---------------------------

/**
 * 点击切换主题
 */
function changeTheme() {
    const white = document.querySelector('.readerControls_item.white')
    const dark = document.querySelector('.readerControls_item.dark')
    white && pressMouseKey(white);
    dark && pressMouseKey(dark);
}

// --------------------------- 导出笔记 ---------------------------

/**
 * 获取格式化后的内容
 * @param {string} prefix
 * @param {string} para
 */
function formatContent(prefix, para) {
    let result = [];
    let contents = para.split('\n');
    for (let i = 0; i < contents.length; i++) {
        contents[i].replace(/\s*/g, '').length > 0 &&
        result.push(prefix + contents[i]);
    }
    return result.join('\n' + prefix + '\n');
}

/**
 * 获取格式化后的想法
 * @param {string} para
 * @param {string} thought
 */
function formatNoteThought(para, thought) {
    let t = formatContent('  > ', para);
    let l = '    >> 想法：\n    >>';
    let p = formatContent('    >> ', thought);
    return [t, l, p].join('\n') + '\n';
}

/**
 * 获取格式化后的段落
 * @param {string} para
 */
function formatNoteParagraph(para) {
    return formatContent('  > ', para) + '\n';
}

/**
 * 获取格式化后的章节标题
 * @param {string} title
 */
function formatNoteTitle(title) {
    return '## ' + title + '\n';
}

/**
 * 获取格式化后的书名标题
 * @param {string} header
 */
function formatNoteHeader(header) {
    return '# 《' + header + '》读书笔记\n';
}

/**
 * 导出笔记
 */
function exportNotes() {
    let notes_elements = document.querySelectorAll('.sectionListItem');
    if (notes_elements.length === 0) {
        return alert('你还没有做笔记哦！');
    }

    let book = document.querySelector('.readerCatalog_bookInfo_title_txt').innerText;
    let notes = [formatNoteHeader(book)];
    for (let i = 0; i < notes_elements.length; i++) {
        let ele = notes_elements[i];
        let titles = ele.getElementsByClassName('sectionListItem_title');
        let abstracts = ele.getElementsByClassName('abstract');
        let texts = ele.getElementsByClassName('text');
        titles.length > 0 && notes.push(formatNoteTitle(titles[0].innerText));
        if (abstracts.length > 0) {
            const note = formatNoteThought(abstracts[0].innerText, texts[0].innerText)
            notes.push(note);
        } else {
            notes.push(formatNoteParagraph(texts[0].innerText));
        }
    }
    savedNotes(`${book}.md`, notes.join('\n'));
}

// --------------------------- 缓存数据 ---------------------------

const Action = {
    ScrollToEnd: 1,
    ReadingFinished: 2
}

const Cache = {
    HasSelection: false
}

// --------------------------- 选中状态 ---------------------------

/**
 * 监听选中状态
 */
function watchSelection() {
    document.addEventListener('selectionchange', function () {
        const selection = window.getSelection();
        Cache.HasSelection = Boolean(selection && !selection.isCollapsed);
    });
}

// Live collections follow replaced panels without retaining any old toolbars.
const panels = ['reader_toolbar_container', 'readerCatalog', 'readerNotePanel']
    .map(name => document.getElementsByClassName(name));
function interactionOpen() {
    if (Cache.HasSelection || document.getElementById('wxreader-large-catalog')) return true;
    return panels.some(group => Array.prototype.some.call(group, panel => {
        const bounds = panel.getBoundingClientRect();
        return bounds.width > 0 && bounds.height > 0 && bounds.bottom > 0 && bounds.top < innerHeight &&
            bounds.right > 0 && bounds.left < innerWidth && getComputedStyle(panel).visibility !== 'hidden';
    }));
}

// --------------------------- 自动滚动 ---------------------------

/**
 * 是否已滚动到底部
 */
function isScrollToEnd() {
    // Chromium rounds heights but exposes fractional offsets at 125% / 150% scaling.
    const root = document.scrollingElement || document.documentElement;
    return root.clientHeight > 0 && root.scrollHeight - root.clientHeight - root.scrollTop <= 1;
}

// Only the automatic-reading tick can request a turn. A scroll event and the tick
// used to race, repeatedly queuing Right before the new chapter started loading.
let turn = null;
let nextCheck = 0;
function resetChapterTurn() {
    turn = null;
    nextCheck = 0;
}

function visible(el) {
    return el && el.getClientRects().length && getComputedStyle(el).visibility !== 'hidden';
}

function forwardButton() {
    const candidates = document.querySelectorAll(
        '.readerFooter_button, .readerFooter button, .readerFooter a, .readerFooter [role="button"]');
    for (const el of candidates) {
        if (!visible(el) || el.matches(':disabled,[disabled],[aria-disabled="true"],[hidden]')) continue;
        const text = (el.innerText || '').trim() || el.getAttribute('aria-label') || el.title || '';
        const label = text.replace(/\s+/g, '');
        // A long chapter is split into multiple vertical pages with the same URL.
        // Only match the reader footer, never the horizontal pager or purchase actions.
        if (/^(?:进入)?下一?[页頁][>›»→]?$/.test(label)) return {button: el, kind: 'page'};
        if (/^(?:进入)?下一(?:章|节|篇|回|卷)(?:[>›»→]|[:：].*)?$/.test(label)) {
            return {button: el, kind: 'chapter'};
        }
    }
    return null;
}

/**
 * 切换下一章
 */
function nextChapter() {
    // Revalidate after the asynchronous round trip to Qt. The reader may already
    // have navigated, or the user might have opened the catalogue meanwhile.
    if (isPageLoading() || interactionOpen() || !isScrollToEnd()) return;
    const now = performance.now();
    if (turn && turn.url !== location.href) return;
    const forward = forwardButton();
    if (!forward) {
        if (visible(document.querySelector('.readerFooter_ending'))) {
            if (turn && turn.done) return;
            turn = {url: location.href, done: true};
            updateState('全书完.');
            sendAction(Action.ReadingFinished);
            if (!window.wxReaderScheduled) alert('全书完.');
        } else {
            updateState('等待翻页按钮');
        }
        return;
    }
    const {button, kind} = forward;
    if (turn && !turn.done && turn.kind === 'page' &&
        (kind !== turn.kind || (turn.loading && turn.button !== button))) {
        // A short final page may fit without scrolling. Its new footer must not
        // receive a retry meant for the previous page. Give it a fresh turn.
        resetChapterTurn();
        nextCheck = now + 1000;
        return;
    }
    if (!turn) {
        turn = {url: location.href, button, kind, started: now, fallback: false, loading: false};
        nextCheck = now + 3000;
        updateState(kind === 'page' ? '正在翻到下一页' : '正在切换下一章');
        // The live reader handles its keyboard shortcut even when minimized. This
        // dispatch stays within the page and never sends a key to another application.
        fireKeyEvent(39);
    } else if (!turn.done && !turn.loading && !turn.fallback && now - turn.started >= 3000 &&
               turn.button === button) {
        turn.fallback = true;
        nextCheck = now + 6000;
        button.click();
    } else if (!turn.done && now - turn.started >= 9000) {
        updateState('翻页未响应，请点击页底按钮或重新开启自动阅读');
        nextCheck = now + 3000;
    }
}

/**
 * 页面是否正在加载中
 * @return {boolean}
 */
function isPageLoading() {
    return visible(document.querySelector('.readerChapterContentLoading'));
}

/**
 * 执行滚动
 * 调用此方法的间隔必须大于 16.7 ms
 */
function doScroll(offset_y = 0) {
    if (isPageLoading()) {
        if (turn) turn.loading = true;
        updateState("页面加载中...");
        return;
    }

    if (interactionOpen()) {
        updateState("暂停");
        return;
    }

    if (turn && turn.url !== location.href) {
        resetChapterTurn();
        nextCheck = performance.now() + 1000;
    }
    if (isScrollToEnd()) {
        const now = performance.now();
        if (now >= nextCheck) {
            nextCheck = now + 500;
            sendAction(Action.ScrollToEnd);
        }
        return;
    }

    resetChapterTurn();
    const top = (document.scrollingElement || document.documentElement).scrollTop + offset_y;
    scroll({left: 0, top: top, behavior: 'auto'});
    updateState(`自动阅读中...`);
}

// Called from the isolated application world. Never return page text or login data.
function timerState(scheduled) {
    window.wxReaderScheduled = scheduled;
    let state = 'ready';
    if (!navigator.onLine) state = 'offline';
    else if (Array.from(document.querySelectorAll('.readerTopBar_link,.readerTopBar_right button'))
                     .some(el => /^(?:扫码|微信)?登录$/.test(el.textContent.trim())) ||
             Array.from(document.querySelectorAll('.login_dialog,.wr_login_dialog,.loginDialog,.loginPanel,.wr_login_container,.login_qrcode,.wr_login_qrcode,.login_scan'))
                  .some(visible)) state = 'login';
    else if (/服务器过载|网页无法|访问异常/.test(document.title)) state = 'error';
    else if (isPageLoading() || !document.querySelector('.readerChapterContent,.readerChapterContent_container,.readerFooter_button,.readerFooter_ending')) state = 'loading';
    else if (Array.from(document.querySelectorAll('.reader_paywall,.reader_needPay_content,.readerChapterContent_needPay,.readerMemberCard')).some(visible)) state = 'blocked';
    else if (interactionOpen()) state = 'interaction';
    return JSON.stringify({state, y: window.scrollY, page: location.pathname + location.search});
}

// Use the same native table of contents and chapter clicks as the manual control.
function openFirstChapter(openPanel) {
    const panel = document.querySelector('.readerCatalog');
    if (!panel || !panel.getClientRects().length) {
        if (openPanel) {
            const button = document.querySelector(".readerControls_item.catalog,button[title='目录'],button[aria-label='目录']");
            if (button) button.click();
        }
        return 'wait';
    }
    let row;
    const first = panel.querySelector('[data-wxr="first"]');
    if (first) {
        first.click();
        row = panel.querySelector('[data-wxr-opening]');
    } else {
        const list = panel.querySelector('.readerCatalog_list');
        if (!list || list.hasAttribute('data-wxr-catalog')) return 'wait';
        const rows = Array.from(list.querySelectorAll('.readerCatalog_list_item'));
        if (!rows.length || rows.length >= 300) return 'wait';
        const cover = item => /^(扉页|封面|版权页|书名页|版权信息)$/.test(item.textContent.trim());
        if (cover(rows[rows.length - 1]) && !cover(rows[0])) rows.reverse();
        while (rows.length > 1 && cover(rows[0])) rows.shift();
        if (rows.length > 1 && rows[0].querySelector('.readerCatalog_list_item_level_1') &&
            rows[1].querySelector('.readerCatalog_list_item_level_2')) rows.shift();
        row = rows[0];
    }
    if (!row) return 'wait';
    (row.querySelector('.readerCatalog_list_item_title_text, .readerCatalog_list_item_title') || row).click();
    return 'chosen';
}

Object.assign(window, { changeTheme, exportNotes, nextChapter, doScroll, resetChapterTurn, timerState, openFirstChapter });
watchSelection();
Object.defineProperty(window, '__wxReaderPageInstalled', {value: true});
})();
