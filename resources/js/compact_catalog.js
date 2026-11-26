/* Window long catalogues while keeping the genuine chapter, bookmark and lock controls. */
(function () {
    "use strict";
    if (window.top !== window || window.__wxReaderLargeCatalog) return;
    var rowHeight = 44;
    var minimumRows = 300;
    var active = null;
    var trigger = ".readerControls_item.catalog, button[title='目录'], button[aria-label='目录']";
    var cover = /^(扉页|封面|书名页|版权页|版权信息)$/;

    function titleOf(row) {
        var node = row.querySelector(".readerCatalog_list_item_title_text, .readerCatalog_list_item_title");
        return (node || row).textContent.trim();
    }
    function visible(area) {
        var rect = area.getBoundingClientRect();
        return rect.width > 0 && rect.height > 0 && rect.right > 0 && rect.left < innerWidth &&
            rect.bottom > 0 && rect.top < innerHeight && getComputedStyle(area).visibility !== "hidden";
    }
    function ensureStyle() {
        if (document.getElementById("wxreader-catalog-style")) return;
        var style = document.createElement("style");
        style.id = "wxreader-catalog-style";
        style.textContent =
            '[data-wxr-catalog]{position:relative!important;box-sizing:content-box!important;height:var(--wxr-height)!important;padding:0!important;margin:0!important;overflow-anchor:none}' +
            '[data-wxr-catalog]>.readerCatalog_list_item{display:none!important}' +
            '[data-wxr-catalog]>.readerCatalog_list_item[data-wxr-slot]{display:block!important;position:absolute!important;top:var(--wxr-top)!important;left:0!important;right:0!important;box-sizing:border-box!important;height:44px!important;min-height:0!important;max-height:44px!important;margin:0!important;overflow:hidden}' +
            '[data-wxr-catalog] .readerCatalog_list_item_inner{height:44px!important;min-height:0!important;box-sizing:border-box!important}' +
            '[data-wxr-catalog] .readerCatalog_list_item_title_text{overflow:hidden;white-space:nowrap;text-overflow:ellipsis}' +
            '[data-wxr-opening]{box-shadow:inset 3px 0 #47a56a!important;background-color:rgba(90,169,108,.15)!important}' +
            '[data-wxr-area]{overflow-y:auto!important;overscroll-behavior:contain;overflow-anchor:none;scroll-behavior:auto!important}' +
            '[data-wxr-native-arrow]{display:none!important}' +
            '#wxreader-large-catalog{display:flex;align-items:center;flex-wrap:wrap;padding:5px 8px;flex-shrink:0;font:13px/1.45 "Microsoft YaHei UI",sans-serif;color:inherit}' +
            '#wxreader-large-catalog button{padding:4px 7px;margin:1px 3px 1px 0;border:1px solid #9997;background:transparent;color:inherit;font:inherit;cursor:pointer;border-radius:4px}' +
            '#wxreader-large-catalog button:focus,#wxreader-large-catalog button:hover{background:rgba(100,150,114,.16)}' +
            '#wxreader-large-catalog .wxr-note{margin-left:3px}';
        document.head.appendChild(style);
    }
    function attach(list) {
        var area = list.closest(".readerCatalog_list_scroll_area") || list.parentElement;
        if (!area || !area.parentElement) return;
        var rows = [], shown = [], current = -1, opening = -1, reverse = false;
        var frame = 0, initial = 0, checkTimer = 0, afterClick = 0, lastStart = -1, lastCount = -1;
        var firstVisibleAt = Date.now(), hasOpened = false, needsSnapshot = false, disposed = false;
        var originalArrow = null, jumpArrow = null, jumpToTop = false;
        ensureStyle();
        var toolbar = document.createElement("div");
        toolbar.id = "wxreader-large-catalog";
        toolbar.setAttribute("role", "toolbar");
        toolbar.setAttribute("aria-label", "长目录");
        toolbar.innerHTML = '<button type="button" data-wxr="sort">切为倒序</button>' +
            '<button type="button" data-wxr="first">定位开篇</button><button type="button" data-wxr="current">当前章</button>' +
            '<button type="button" data-wxr="native">原目录</button><span class="wxr-note" role="status"></span>';
        var note = toolbar.querySelector(".wxr-note");
        var sortButton = toolbar.querySelector('[data-wxr="sort"]');
        var marked = null;
        area.parentElement.insertBefore(toolbar, area);
        list.setAttribute("data-wxr-catalog", "");
        area.setAttribute("data-wxr-area", "");

        // The unlabelled stock arrow travels between the ends; it does not reverse chapters.
        // Keep the same position and appearance, but jump once instead of travelling through all rows.
        var panel = area.closest(".readerCatalog") || area.parentElement;
        originalArrow = panel.querySelector(".readerCatalog_scroller");
        if (originalArrow && originalArrow.parentElement) {
            jumpArrow = originalArrow.cloneNode(false);
            jumpToTop = originalArrow.classList.contains("rotate");
            jumpArrow.removeAttribute("id");
            jumpArrow.setAttribute("data-wxr-jump", "");
            jumpArrow.setAttribute("role", "button");
            jumpArrow.tabIndex = 0;
            originalArrow.parentElement.insertBefore(jumpArrow, originalArrow);
            originalArrow.setAttribute("data-wxr-native-arrow", "");
            jumpArrow.addEventListener("click", jump);
            jumpArrow.addEventListener("keydown", jumpKey);
            drawArrow();
        }
        function drawArrow() {
            if (!jumpArrow) return;
            jumpArrow.classList.toggle("rotate", jumpToTop);
            var label = jumpToTop ? "跳到目录开头" : "跳到目录末尾";
            jumpArrow.title = label; jumpArrow.setAttribute("aria-label", label);
        }
        function jump(event) {
            event.preventDefault(); event.stopPropagation();
            hasOpened = true;
            if (initial) { cancelAnimationFrame(initial); initial = 0; }
            var top = jumpToTop;
            area.scrollTop = top ? 0 : area.scrollHeight;
            jumpToTop = !top;
            drawArrow(); paint(true);
        }
        function jumpKey(event) {
            if (event.key === "Enter" || event.key === " ") jump(event);
        }
        function clearSlot(row) {
            row.removeAttribute("data-wxr-slot");
            row.style.removeProperty("--wxr-top");
        }
        function snapshot() {
            rows = Array.prototype.filter.call(list.children, function (el) {
                return el.classList.contains("readerCatalog_list_item");
            });
            if (rows.length < minimumRows) { dispose(); return false; }
            if (cover.test(titleOf(rows[rows.length - 1])) && !cover.test(titleOf(rows[0]))) rows.reverse();
            current = rows.indexOf(list.querySelector(".readerCatalog_list_item_selected"));
            opening = 0;
            while (opening < rows.length - 1 && cover.test(titleOf(rows[opening]))) opening++;
            if (opening + 1 < rows.length && rows[opening].querySelector(".readerCatalog_list_item_level_1") &&
                rows[opening+1].querySelector(".readerCatalog_list_item_level_2")) opening++;
            list.style.setProperty("--wxr-height", rows.length * rowHeight + "px");
            lastStart = -1;
            needsSnapshot = false;
            return true;
        }
        function paint(force) {
            if (disposed || (needsSnapshot && !snapshot())) return;
            var h = area.clientHeight || 650;
            if (jumpArrow && h < rows.length * rowHeight) {
                var direction = jumpToTop;
                if (area.scrollTop <= 1) direction = false;
                else if (area.scrollTop + h >= rows.length * rowHeight - 1) direction = true;
                if (direction !== jumpToTop) { jumpToTop = direction; drawArrow(); }
            }
            var start = Math.max(0, Math.min(rows.length-1, Math.floor(area.scrollTop / rowHeight) - 4));
            var count = Math.min(rows.length-start, Math.ceil(h/rowHeight)+9);
            if (!force && start === lastStart && count === lastCount) return;
            lastStart = start; lastCount = count;
            var next = [];
            for (var i = start; i < start + count; i++) {
                var row = rows[reverse ? rows.length - 1 - i : i];
                next.push(row);
                if (row.getAttribute("data-wxr-slot") !== String(i)) {
                    row.setAttribute("data-wxr-slot", String(i));
                    row.style.setProperty("--wxr-top", String(i*rowHeight)+"px");
                }
            }
            shown.forEach(function (row) { if (next.indexOf(row) < 0) clearSlot(row); });
            shown = next;
        }
        function later() {
            if (!frame) frame = requestAnimationFrame(function () { frame = 0; paint(false); });
        }
        function locate(index) {
            if (index < 0) index = 0;
            var pos = reverse ? rows.length-index-1 : index;
            area.scrollTop = Math.max(0, pos*rowHeight - (area.clientHeight||650)/2 + rowHeight/2);
            paint(true);
        }
        function unmark() { if (marked) marked.removeAttribute("data-wxr-opening"); marked = null; }
        function onToolbar(event) {
            var control = event.target.closest("button[data-wxr]");
            if (!control || (needsSnapshot && !snapshot())) return;
            event.preventDefault(); event.stopPropagation();
            hasOpened = true;
            // A very early user input takes precedence over the site's opening animation.
            if (initial) { cancelAnimationFrame(initial); initial = 0; }
            unmark();
            note.textContent = "";
            switch (control.getAttribute("data-wxr")) {
                case "sort":
                    reverse = !reverse;
                    sortButton.textContent = reverse ? "切为正序" : "切为倒序";
                    area.scrollTop = 0; paint(true); break;
                case "first":
                    reverse = false; sortButton.textContent = "切为倒序";
                    marked = rows[opening]; marked.setAttribute("data-wxr-opening","");
                    locate(opening); note.textContent = "点高亮章节进入"; break;
                case "current":
                    current = rows.indexOf(list.querySelector(".readerCatalog_list_item_selected"));
                    locate(current); break;
                case "native":
                    dispose(); break;
            }
        }
        function isStillOpen() {
            if (disposed) return;
            if (!list.isConnected || !toolbar.isConnected) { dispose(); return; }
            if (visible(area)) hasOpened = true;
            else if (hasOpened || Date.now() - firstVisibleAt > 1500) dispose();
        }
        function trackInput() {
            // Observe the visible panel before the site handles a close, even if no
            // animation frame has run since open. Check again after its DOM update.
            if (!hasOpened && visible(area)) hasOpened = true;
            if (!afterClick) afterClick = setTimeout(function () { afterClick = 0; isStillOpen(); }, 0);
        }
        function dispose() {
            if (disposed) return;
            disposed = true;
            if (frame) cancelAnimationFrame(frame);
            if (initial) cancelAnimationFrame(initial);
            if (checkTimer) clearInterval(checkTimer);
            if (afterClick) clearTimeout(afterClick);
            observer.disconnect();
            visibilityObserver.disconnect();
            document.removeEventListener("click", trackInput, true);
            document.removeEventListener("keydown", trackInput, true);
            window.removeEventListener("resize", later);
            window.removeEventListener("pagehide", dispose);
            window.removeEventListener("popstate", dispose);
            area.removeEventListener("scroll", later);
            toolbar.removeEventListener("click", onToolbar);
            if (jumpArrow) {
                jumpArrow.removeEventListener("click", jump);
                jumpArrow.removeEventListener("keydown", jumpKey);
                jumpArrow.remove(); originalArrow.removeAttribute("data-wxr-native-arrow");
            }
            shown.forEach(clearSlot); shown.length = 0; rows.length = 0; unmark();
            list.removeAttribute("data-wxr-catalog"); list.style.removeProperty("--wxr-height");
            area.removeAttribute("data-wxr-area"); toolbar.remove();
            active = null;
        }
        // Re-index only for actual chapter-list changes, never for a scroll or style update.
        var observer = new MutationObserver(function () { needsSnapshot = true; later(); });
        var visibilityObserver = new MutationObserver(isStillOpen);
        active = {list:list,dispose:dispose};
        if (!snapshot()) return;
        paint(true);
        toolbar.addEventListener("click", onToolbar);
        area.addEventListener("scroll", later, {passive:true});
        window.addEventListener("resize", later);
        window.addEventListener("pagehide", dispose);
        window.addEventListener("popstate", dispose);
        observer.observe(list, {childList:true});
        for (var ancestor = area; ancestor && ancestor !== document.documentElement; ancestor = ancestor.parentElement) {
            visibilityObserver.observe(ancestor, {attributes:true, attributeFilter:["class","style","hidden","aria-hidden"], childList:true});
        }
        document.addEventListener("click", trackInput, true);
        document.addEventListener("keydown", trackInput, true);
        checkTimer = setInterval(isStillOpen, 300);
        initial = requestAnimationFrame(function () {
            initial = requestAnimationFrame(function () {
                initial = 0; if (visible(area)) { hasOpened = true; locate(current); }
            });
        });
    }
    function triggerCapture(event) {
        if (!event.target.closest || !event.target.closest(trigger)) return;
        if (location.origin !== "https://weread.qq.com" || !/^\/web\/reader\//.test(location.pathname)) return;
        var list = document.querySelector("ul.readerCatalog_list");
        if (!list || list.children.length < minimumRows) return;
        if (active && active.list !== list) active.dispose();
        if (active) return;
        var area = list.closest(".readerCatalog_list_scroll_area") || list.parentElement;
        if (area && visible(area)) return;
        // Do not consume the click: the official reader opens and owns its real panel.
        attach(list);
    }
    document.addEventListener("click", triggerCapture, true);
    Object.defineProperty(window, "__wxReaderLargeCatalog", {value:true});
})();
