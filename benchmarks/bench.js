/* Offline performance comparison using the same saved 3,338-row directory in both builds. */
(function () {
    function wait(ms) { return new Promise(function(resolve){ setTimeout(resolve,ms); }); }
    function pct(v,q) { var x=v.slice().sort(function(a,b){return a-b;});return Math.round(x[Math.min(x.length-1,Math.floor(q*x.length))]*100)/100; }
    function click(sel) { var el=document.querySelector(sel);if(!el)throw new Error("Missing "+sel);el.click(); }
    function open(){click(".readerControls_item.catalog");}
    function ctrl(action){click('#wxreader-large-catalog button[data-wxr="'+action+'"]');}
    function shown(){return document.querySelectorAll("[data-wxr-slot]");}
    async function cleanup() { for(var t=0; t<26 && document.getElementById("wxreader-large-catalog");t++) await wait(25); return !document.getElementById("wxreader-large-catalog"); }
    window.qaBench=async function(fixed,reps) {
        var s=[],w=[],max=0;
        open(); await wait(130);
        for(var i=0;i<reps;i++){
            var start=performance.now();if(fixed)ctrl("sort");else click("#normalSort");
            area.getBoundingClientRect();area.scrollHeight;s.push(performance.now()-start);
            for(var j=0;j<4;j++){
                start=performance.now();area.scrollTop=((i*97+j*757)%3338)*44;area.getBoundingClientRect();area.scrollHeight;
                w.push(performance.now()-start);await wait(30);
                max=Math.max(max,fixed?shown().length:list.children.length);
            }
        }
        var result={maxRows:max,sort_p50_ms:pct(s,.5),sort_p95_ms:pct(s,.95),scroll_dispatch_p95_ms:pct(w,.95)};
        if(fixed) {
            area.scrollTop=area.scrollHeight;await wait(100);
            click("[data-wxr-jump]");result.jump_to_start=area.scrollTop;
            click("[data-wxr-jump]");result.jump_to_end=area.scrollTop+area.clientHeight>=area.scrollHeight-1;
            if(result.jump_to_start!==0 || !result.jump_to_end)throw new Error("End jump failed");
            ctrl("sort");
            var last=list.lastElementChild;
            result.locked=last.classList.contains("readerCatalog_list_item_disabled") && last.hasAttribute("data-wxr-slot");
            if(last.getBoundingClientRect().top>area.getBoundingClientRect().top+2)throw new Error("Wrong reverse order");
            ctrl("first");
            var genuine=list.querySelector("[data-wxr-opening] .readerCatalog_list_item_title_text");
            if(!genuine || genuine.getBoundingClientRect().height<=0)throw new Error("Opening chapter not visible");
            genuine.click();
            result.picked=window.qaChoices[window.qaChoices.length-1];
            result.cleanup=await cleanup() && shown().length===0 && !list.hasAttribute("data-wxr-catalog");
            open();await wait(85);ctrl("native");await wait(100);
            result.fallback=!list.hasAttribute("data-wxr-catalog") && catalog.style.display==="block";
            click("#normalClose");await wait(40);
            // Reopen without the usual button and scroll before the observer runs.
            function topRow(){
                var b=area.getBoundingClientRect();
                return document.elementFromPoint(b.left+b.width/2,b.top+1).closest(".readerCatalog_list_item");
            }
            catalog.style.display="block";area.scrollTop=21000;
            var nativeAnchor=topRow();
            await wait(140);
            result.open_panel_preserved=!!nativeAnchor && shown().length>0 && topRow()===nativeAnchor;
            click("#normalClose");await cleanup();
        } else click("#normalClose");
        return result;
    };
    window.qaSoakCycle=async function(){
        open();await wait(110);
        ctrl("sort");area.scrollTop=area.scrollHeight*.77;await wait(70);
        var n=shown().length;ctrl("current");await wait(70);click("[data-wxr-jump]");click("[data-wxr-jump]");ctrl("first");
        click("#normalClose");return {rows:n,cleanup:await cleanup() && shown().length===0};
    };
})();
