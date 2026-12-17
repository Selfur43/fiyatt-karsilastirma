"""Session source replacement with no cross-source deletion."""
import hashlib

def upsert_source(store,filename,content,report,records,issues):
    if not filename or not isinstance(content,bytes):raise ValueError('Valid filename and bytes required')
    digest=hashlib.sha256(content).hexdigest()
    store[filename]={'hash':digest,'report':report,'records':records,'issues':issues}
    return digest
