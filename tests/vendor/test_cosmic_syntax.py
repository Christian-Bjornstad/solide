from pathlib import Path
from dataclasses import replace
from solide._vendor.archer.core.models import VariantRecord
from solide._vendor.archer.services.cosmic_syntax import gene_cdna_query,syntax_candidates,syntax_page_identity


def record():return VariantRecord(Path('source.tsv'),1,'SOURCE','BRAF','NM_004333.6:c.1799T>A',
    'p.Val600Glu',genomic_location='chr7:140453136',ref_allele='A',alt_allele='T')


def test_fallback_selects_exact_gene_and_syntax_only():
    v=record();url='https://cancer.sanger.ac.uk/cosmic/mutation/overview?id=123'
    rows=[{'gene':'BRAF','syntax':'c.1799T>A','url':url},
        {'gene':'BRAF2','syntax':'c.1799T>A','url':url+'4'},
        {'gene':'BRAF','syntax':'c.1799T>AA','url':url+'5'},
        {'gene':'BRAF','syntax':'c.1799T>A','url':'https://evil.example/cosmic/mutation/overview?id=1'}]
    assert gene_cdna_query(v)=='BRAF:c.1799T>A'
    assert syntax_candidates(rows,v)==[url]
    assert not gene_cdna_query(replace(v,symbol='BRAF,OTHER'))


def test_fallback_checks_returned_genomic_span_and_never_uses_protein_alone():
    text='Gene name BRAF AA mutation p.V600E CDS mutation c.1799T>A (Substitution) Genomic coordinates GRCh37, 7:140453136..140453136'
    assert syntax_page_identity(text,record())
    for wrong in (text.replace('BRAF','BRAF2'),text.replace('c.1799T>A','c.1799T>G'),
                  text.replace('GRCh37','GRCh38'),text.replace('140453136','140453137')):
        assert not syntax_page_identity(wrong,record())


def test_browser_query_uses_gene_cdna_when_cosmic_id_is_missing(tmp_path):
    from solide._vendor.archer.services.browser_review import BrowserReviewService
    service=BrowserReviewService(profile_root=tmp_path)
    assert service.query_url('COSMIC',record())=='https://cancer.sanger.ac.uk/cosmic/search?q=BRAF%3Ac.1799T%3EA'


def test_optional_deleted_sequence_is_an_alias_but_other_deletion_lengths_are_rejected():
    v=replace(record(),symbol='BRCA2',hgvsc='NM_000059.4:c.5217_5223del')
    url='https://cancer.sanger.ac.uk/cosmic/mutation/overview?id=123'
    assert syntax_candidates([{'gene':'BRCA2','syntax':'c.5217_5223delTTTAAGT','url':url}],v)==[url]
    assert syntax_candidates([{'gene':'BRCA2','syntax':'c.5217_5223delT','url':url}],v)==[]


def test_multiple_exact_syntax_rows_remain_ambiguous_without_visiting_a_candidate(tmp_path,monkeypatch):
    from types import SimpleNamespace
    from solide._vendor.archer.services.browser_review import BrowserReviewService
    urls=['https://cancer.sanger.ac.uk/cosmic/mutation/overview?id=1',
          'https://cancer.sanger.ac.uk/cosmic/mutation/overview?id=2']
    rows=[{'gene':'BRAF','syntax':'c.1799T>A','url':url} for url in urls]
    visits=[]
    page=SimpleNamespace(url='https://cancer.sanger.ac.uk/cosmic/search?q=BRAF',
        goto=lambda url,**kwargs:visits.append(url),locator=lambda _:SimpleNamespace(
            evaluate_all=lambda _:rows,inner_text=lambda:'Search results'))
    service=BrowserReviewService(profile_root=tmp_path)
    monkeypatch.setattr(service,'_raise_for_cosmic_terminal_page',lambda _:None)
    result=service._lookup_cosmic_syntax(page,record(),tmp_path)
    assert result.status=='ambiguous_result' and len(visits)==1
    assert not result.raw.get('screenshots')


def test_cosmic_id_miss_retries_cdna_but_conflict_stops(tmp_path,monkeypatch):
    from solide._vendor.archer.core.models import DatabaseEvidence
    from solide._vendor.archer.services.browser_review import BrowserReviewService
    service=BrowserReviewService(profile_root=tmp_path)
    v=replace(record(),symbol='TP53',hgvsc='c.606del',cosmic_id='COSM123')
    visits=[]
    def syntax(page,variant,directory):
        visits.append(service.query_url('COSMIC',variant))
        return DatabaseEvidence('COSMIC','found',raw={'query_basis':'gene_cdna'})
    monkeypatch.setattr(service,'_lookup_cosmic_syntax',syntax)
    for status in ('not_found','identity_mismatch'):
        monkeypatch.setattr(service,'_lookup_cosmic_with_retry',lambda *args,**kw:DatabaseEvidence('COSMIC',status))
        result=service._lookup_cosmic_variant(None,v,tmp_path,progress=None)
        if status=='not_found':
            assert result.raw['query_attempts']==['COSM123','TP53:c.606del']
            assert result.raw['query_basis']=='gene_cdna'
        else:
            assert result.status=='manual_review'
    assert visits==['https://cancer.sanger.ac.uk/cosmic/search?q=TP53%3Ac.606del']


def test_explicit_deletion_bases_must_not_conflict():
    v=replace(record(),symbol='TP53',hgvsc='c.606delA',genomic_location='chr17:100',
              ref_allele='CT',alt_allele='C')
    url='https://cancer.sanger.ac.uk/cosmic/mutation/overview?id=123'
    for syntax,expected in [('c.606del',True),('c.606delA',True),('c.606delG',False)]:
        row={'gene':'TP53','syntax':syntax,'url':url}
        assert bool(syntax_candidates([row],v)) is expected
        body=f'Gene name TP53 CDS mutation {syntax} Genomic coordinates GRCh37, 17:101..101'
        assert syntax_page_identity(body,v) is expected


def test_unreadable_cosmic_rows_are_not_negative_evidence(tmp_path,monkeypatch):
    from types import SimpleNamespace
    from solide._vendor.archer.services.browser_review import BrowserReviewService
    page=SimpleNamespace(url='https://cancer.sanger.ac.uk/cosmic/search',wait_for_timeout=lambda _:None,
        goto=lambda *a,**kw:None,locator=lambda _:SimpleNamespace(
            evaluate_all=lambda _:[{'gene':'','syntax':''}],inner_text=lambda:'Search results'))
    service=BrowserReviewService(profile_root=tmp_path)
    monkeypatch.setattr(service,'_raise_for_cosmic_terminal_page',lambda _:None)
    assert service._lookup_cosmic_syntax(page,record(),tmp_path).status=='layout_changed'


def test_delayed_syntax_rows_and_original_deletion_retry(tmp_path,monkeypatch):
    from types import SimpleNamespace
    from solide._vendor.archer.services.browser_review import BrowserReviewService
    from solide._vendor.archer.core.models import DatabaseEvidence
    from solide.evidence import query_record
    from solide.models import Variant
    v=Variant(gene='TP53',coding='c.606delT',transcript='NM_000546.6',assembly='GRCh37',
              corrected_hgvs='NM_000546.6:c.606del',nomenclature_verified=True,controlled_genomic='chr17-100-CA-C')
    record=query_record(v,'COSMIC')
    service=BrowserReviewService(profile_root=tmp_path)
    url='https://cancer.sanger.ac.uk/cosmic/mutation/overview?id=123'
    visits=[]
    waits=[]
    def rows(_):
        if len(visits)==1 or len(waits)<6:return []
        return [{'gene':'TP53','syntax':'c.606delT','url':url}]
    page=SimpleNamespace(url='https://cancer.sanger.ac.uk/cosmic/search',
        goto=lambda u,**kw:visits.append(u),wait_for_timeout=waits.append,
        locator=lambda _:SimpleNamespace(evaluate_all=rows,inner_text=lambda:'Legacy Mutations (0)\nMutations (0)'))
    for name in ('_wait_between_queries','_ensure_cosmic_grch37','_verify_cosmic_grch37','_wait_for_cosmic_result'):
        monkeypatch.setattr(service,name,lambda *a,**kw:None)
    overview='Gene name TP53 CDS mutation c.606delT Genomic coordinates GRCh37, 17:101..101 Legacy Identifier COSM123'
    monkeypatch.setattr(service,'_cosmic_section',lambda *_:SimpleNamespace(inner_text=lambda:overview))
    monkeypatch.setattr(service,'_capture_cosmic_result',lambda *_:DatabaseEvidence('COSMIC','found'))
    result=service._lookup_cosmic_syntax(page,record,tmp_path)
    assert result.status=='found' and result.raw['query_basis']=='gene_cdna'
    assert result.raw['query_attempts']==['TP53:c.606del','TP53:c.606delT']
    assert visits[0].endswith('TP53%3Ac.606del') and visits[1].endswith('TP53%3Ac.606delT')
    assert visits[2:]==[url] and result.raw['syntax_polls']>=5


def test_legacy_zero_alone_does_not_prove_cdna_miss(tmp_path):
    from types import SimpleNamespace
    from solide._vendor.archer.services.browser_review import BrowserReviewService
    page=SimpleNamespace(url='https://cancer.sanger.ac.uk/cosmic/search',wait_for_timeout=lambda _:None,
        goto=lambda *a,**kw:None,locator=lambda _:SimpleNamespace(
            evaluate_all=lambda _:[],inner_text=lambda:'Legacy Mutations (0)'))
    service=BrowserReviewService(profile_root=tmp_path)
    assert service._lookup_cosmic_syntax(page,record(),tmp_path).status=='transient'


def test_gene_prefixed_link_must_agree_with_the_row_gene():
    url='https://cancer.sanger.ac.uk/cosmic/mutation/overview?id=123'
    row={'gene':'BRAF','syntax':'BRAF:c.1799T>A','url':url}
    assert syntax_candidates([row],record())==[url]
    assert not syntax_candidates([{**row,'syntax':'OTHER:c.1799T>A'}],record())
