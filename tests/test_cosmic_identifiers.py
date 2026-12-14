import pytest
from solide.models import Variant
from solide.evidence import query_record

@pytest.mark.parametrize('value,expected',[
    ('COSM476','COSM476'),('cosm476','COSM476'),('COSV56056643','COSV56056643'),
    ('catalog: COSM476, cosv56056643','COSM476,COSV56056643'),
])
def test_supported_cosmic_identifiers_are_not_lost_before_browser_search(value,expected):
    v=Variant(gene='BRAF',assembly='GRCh37',variant_id=value)
    assert query_record(v,'COSMIC').cosmic_id==expected


def test_cosmic_retains_cdna_without_transcript_only_with_genomic_context():
    from solide._vendor.archer.services.cosmic_syntax import gene_cdna_query
    v=Variant(gene='TP53',assembly='GRCh37',coding='c.606del',
              locus='chr17:100',ref='AG',alt='A')
    assert gene_cdna_query(query_record(v,'COSMIC'))=='TP53:c.606del'
    v.locus=''
    with pytest.raises(ValueError):
        query_record(v,'COSMIC')


def test_old_cosmic_misses_with_usable_genomic_context_are_requeued():
    from solide.evidence import assess_evidence,build_search_plan,cosmic_attempt_summary
    from solide.models import Session
    from solide.reporting import _vpm_compact
    v=Variant(gene='TP53',assembly='GRCh37',coding='c.606del',selected=True,
              variant_id='COSM123',locus='chr17:100',ref='AG',alt='A')
    session=Session(variants=[v])
    item={'database':'COSMIC','status':'not_found','fingerprint':v.fingerprint('Other'),
          'raw':{'query_attempts':['COSM123']}}
    v.evidence['COSMIC']=item
    assert assess_evidence(v,item,session).label=='Recheck required'
    assert build_search_plan(session,['COSMIC'])=={(v.id,'COSMIC')}
    assert 'Nytt COSMIC-søk' in _vpm_compact(v,'COSMIC',session)
    item['raw'].update(query_attempts=['COSM123','TP53:c.606del'],exact_syntax_hits=0)
    assert cosmic_attempt_summary(item)=='ID × 1 → gen + cDNA → eksakte treff: 0'
    assert assess_evidence(v,item,session).label=='Recheck required'
    item['raw']['syntax_search_version']=2
    assert assess_evidence(v,item,session).label=='No match'
    assert not build_search_plan(session,['COSMIC'])
    item['raw']={'query_attempts':['COSM123']}
    v.locus=''
    item['fingerprint']=v.fingerprint('Other')
    assert not build_search_plan(session,['COSMIC'])
