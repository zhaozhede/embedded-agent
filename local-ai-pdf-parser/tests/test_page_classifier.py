from app.parser.page_classifier import PageClassifier


def test_classify_text_page():
    clf = PageClassifier()
    result = clf.classify("This is a long text paragraph with many words. " * 50, 0, 0)
    assert result["page_type"] == "text"
    assert result["needs_vision"] is False


def test_classify_blank_page():
    clf = PageClassifier()
    result = clf.classify("", 0, 0)
    assert result["page_type"] == "blank"


def test_classify_diagram_page():
    clf = PageClassifier()
    result = clf.classify("波形图如下所示", 0, 0)
    assert result["page_type"] == "diagram"
    assert result["needs_vision"] is True


def test_short_text_with_image_needs_page_ocr():
    clf = PageClassifier()
    result = clf.classify("ESP8266WIFI 模块\nwww.example.com\n22\n3.4.7 配置为服务器：", 1, 0)

    assert result["page_type"] in {"figure", "scanned"}
    assert result["needs_page_ocr"] is True
