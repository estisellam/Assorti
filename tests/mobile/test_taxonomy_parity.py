"""Execute the mobile taxonomy and compare it to backend controlled tokens."""
import json
import subprocess

from app.ai.styling import garment_vocab as vocabulary


def test_mobile_review_vocabulary_matches_backend():
    script = r'''
const fs = require('fs'), ts = require('./mobile/node_modules/typescript');
const source = fs.readFileSync('mobile/src/components/wardrobe/garmentTaxonomy.ts','utf8');
const compiled = ts.transpileModule(source, {compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022}}).outputText;
const moduleCopy = {exports:{}};
new Function('exports','module',compiled)(moduleCopy.exports,moduleCopy);
console.log(JSON.stringify(moduleCopy.exports));
'''
    result = subprocess.run(['node', '-e', script], capture_output=True, text=True, check=True, timeout=10)
    mobile = json.loads(result.stdout)
    for name in ('COLORS', 'COLOR_DETAILS', 'PATTERNS', 'PATTERN_DETAILS', 'MATERIALS', 'TEXTURES', 'LAYER_ROLES', 'PATTERN_SCALES', 'FITS', 'SLEEVES', 'NECKLINES', 'HEEL_CATEGORIES', 'REVIEW_BUCKETS'):
        assert set(mobile[name]) == set(getattr(vocabulary, name)), name
    for bucket, subtypes in vocabulary.SUBTYPES.items():
        assert set(mobile['SUBTYPES'][bucket]) == set(subtypes)
    assert mobile['BUCKET_TO_CATEGORY_SLUG'] == vocabulary.BUCKET_TO_CATEGORY_SLUG
    assert mobile['COLOR_DETAIL_FAMILIES'] == vocabulary.COLOR_DETAIL_FAMILIES
