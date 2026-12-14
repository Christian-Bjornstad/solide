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
