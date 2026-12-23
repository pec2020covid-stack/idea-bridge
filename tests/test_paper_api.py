from src.paper_api import NO_ABSTRACT, clean_paper, deduplicate, parse_arxiv_atom, search_papers

ATOM = """<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom" xmlns:arxiv="http://arxiv.org/schemas/atom">
 <entry><id>http://arxiv.org/abs/1234.5678v1</id><published>2024-01-02T00:00:00Z</published>
  <title>LoRa   Sensor Networks</title><summary>We study LoRa.</summary>
  <author><name>A. Author</name></author><link title="pdf" href="http://arxiv.org/pdf/1234.5678v1"/>
  <arxiv:primary_category term="cs.NI"/></entry>
 <entry><id>http://arxiv.org/abs/9999.0001v1</id><published>2023-05-01T00:00:00Z</published>
  <title>No abstract paper</title><summary></summary><arxiv:primary_category term="eess.SP"/></entry>
</feed>"""


def test_parse_arxiv_and_missing_abstract():
    p = parse_arxiv_atom(ATOM)
    assert p[0]["title"] == "LoRa Sensor Networks" and p[0]["category"] == "cs.NI" and p[0]["year"] == "2024"
    assert p[1]["abstract"] == NO_ABSTRACT


def test_duplicates_removed_by_doi_and_title():
    a = clean_paper(dict(title="Deep Learning for X", doi="10.1/abc"))
    b = clean_paper(dict(title="Deep learning for X!", doi="10.1/ABC"))
    c = clean_paper(dict(title="Deep  Learning for X"))
    d = clean_paper(dict(title="deep learning for x"))
    assert len(deduplicate([a, b])) == 1
    assert len(deduplicate([c, d])) == 1


class DownSession:
    def get(self, *a, **k):
        raise ConnectionError("no internet")


def test_api_failure_uses_cache_or_explains(tmp_path):
    cache = tmp_path / "c.json"
    out = search_papers("lora", session=DownSession(), cache_path=cache)
    assert out["papers"] == [] and "unavailable" in out["message"]
    cache.write_text('{"lora": {"query": "lora", "fetched_date": "2026-10-01", "source_api": "arXiv", '
                     '"papers": [{"title": "T", "abstract": "A"}]}}')
    out = search_papers("LoRa ", session=DownSession(), cache_path=cache)
    assert out["from_cache"] and out["papers"][0]["title"] == "T"


def test_broader_query_and_offline_fallback(tmp_path):
    empty_atom = '<?xml version="1.0" encoding="UTF-8"?><feed xmlns="http://www.w3.org/2005/Atom"></feed>'

    class BroadenSession:
        def __init__(self):
            self.calls = []

        def get(self, url, params=None, **kw):
            self.calls.append((url, params))
            class Resp:
                def raise_for_status(self_r): pass
                def json(self_r): return {"data": []}
            resp = Resp()
            if "arxiv" in url:
                # Strict 5-word AND returns empty; broadened 2-word AND returns ATOM
                sq = (params or {}).get("search_query", "")
                resp.text = ATOM if sq.count(" AND ") <= 1 else empty_atom
            return resp

    cache = tmp_path / "b.json"
    sess = BroadenSession()
    out = search_papers("Explainable Urdu-English phishing message detection", session=sess, cache_path=cache)
    assert len(out["papers"]) == 2 and out["source"] == "arXiv"

    # Offline closest-topic cache fallback works when exact query isn't cached
    out2 = search_papers("Urdu phishing message classifier", session=DownSession(), cache_path=cache)
    assert out2["from_cache"] and len(out2["papers"]) == 2 and "closest cached topic" in out2["message"]
