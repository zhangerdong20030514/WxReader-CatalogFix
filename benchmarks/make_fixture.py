"""Generate an offline chapter list for the catalogue regression checks."""
from html import escape
from pathlib import Path

DESTINATION = Path(__file__).with_name("catalog-section.html")
COUNT = 3338

def chapter(index):
    if index == 0:
        return "扉页", 1
    if index == 1:
        return "史记", 1
    if index == 2:
        return "卷一·五帝本纪第一", 2
    return "测试章节 {:04d}".format(index), 2

def make_row(index):
    title, level = chapter(index)
    classes = ["readerCatalog_list_item"]
    if index == 1:
        classes.append("readerCatalog_list_item_selected")
    locked = index > 18
    if locked:
        classes.append("readerCatalog_list_item_disabled")
    lock = '<div class="readerCatalog_list_item_lock"></div>' if locked else ""
    return (
        '<li class="{}"><div class="readerCatalog_list_item_inner readerCatalog_list_item_level_{}">'
        '<div class="readerCatalog_list_item_info"><div class="readerCatalog_list_item_title">'
        '<div class="readerCatalog_list_item_title_text">{}</div></div>{}</div></div></li>'
    ).format(" ".join(classes), level, escape(title), lock)

if __name__ == "__main__":
    rows = "".join(make_row(index) for index in range(COUNT))
    html = '<section class="ps-container readerCatalog_list_scroll_area"><ul class="readerCatalog_list">{}</ul></section>'.format(rows)
    DESTINATION.write_text(html, encoding="utf8")
    print("Generated {} offline test entries.".format(COUNT))
