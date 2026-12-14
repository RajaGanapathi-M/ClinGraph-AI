from app.core.database import Neo4jDatabase
DDL=[
'CREATE CONSTRAINT cg_id IF NOT EXISTS FOR (n:CGNode) REQUIRE n.id IS UNIQUE',
'CREATE FULLTEXT INDEX cg_fulltext IF NOT EXISTS FOR (e:CGEvidence) ON EACH [e.text, e.title]',
'CREATE VECTOR INDEX cg_vector IF NOT EXISTS FOR (e:CGEvidence) ON (e.embedding) OPTIONS {indexConfig: {`vector.dimensions`:384, `vector.similarity_function`:"cosine"}}',
'CREATE INDEX cg_term IF NOT EXISTS FOR (t:CGTerm) ON (t.name)',
'CREATE INDEX cg_doc IF NOT EXISTS FOR (d:CGDocument) ON (d.ready)']
def setup(db):
    for q in DDL: db.query(q)
    db.query('CALL db.awaitIndexes(300)')
def main():
    with Neo4jDatabase() as db: setup(db)
    print('Schema ready')
if __name__=='__main__': main()
