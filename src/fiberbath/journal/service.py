"""SQLite journal of lot events with per-transaction consumption checks."""
from contextlib import contextmanager
from pathlib import Path
import sqlite3

from .codec import SCHEMA,decode,encode
from .contracts import Conflict,RECORDS,Unknown

_COLUMNS = 'lot,kind,id,generation,digest,payload'


class Ledger:
    def __init__(self,path):
        self.path=Path(path)
        self.path.parent.mkdir(parents=True,exist_ok=True)
        db=self.open()
        try:
            db.executescript(SCHEMA)
        finally:
            db.close()

    def open(self):
        return sqlite3.connect(self.path,timeout=4,isolation_level=None)

    @contextmanager
    def session(self,write=False):
        db=self.open()
        try:
            db.execute('BEGIN IMMEDIATE' if write else 'BEGIN')
            yield Session(db,write)
            db.commit()
        except BaseException:
            db.rollback()
            raise
        finally:
            db.close()


class Session:
    def __init__(self,db,writable):
        self.db=db
        self.writable=writable

    def find(self,lot,kind,key):
        data=self.db.execute(f'SELECT {_COLUMNS} FROM lab_log WHERE lot=? AND kind=? AND id=?',
                             (lot,kind,key)).fetchone()
        if data is None:
            raise Unknown(f'{kind}/{key} is not recorded for {lot}')
        return decode(data).content

    def list(self,lot,kind):
        records=self.db.execute(f'SELECT {_COLUMNS} FROM lab_log WHERE lot=? AND kind=? ORDER BY id',(lot,kind))
        return [decode(record).content for record in records]

    def known_lots(self):
        return [row[0] for row in self.db.execute('SELECT lot FROM lab_log WHERE kind=? ORDER BY lot',('rack',))]

    def revision(self,lot):
        return self.db.execute('SELECT COALESCE(MAX(generation),0) FROM lab_log WHERE lot=?',(lot,)).fetchone()[0]

    def seal(self,lot,kind,body,once=None):
        if not self.writable or kind not in RECORDS:
            raise ValueError('record requires a known writable journal collection')
        key=body['id']
        data,digest=encode(lot,kind,key,body)
        number=self.revision(lot)+1
        try:
            self.db.execute('INSERT INTO lab_log VALUES (?,?,?,?,?,?,?)',(lot,kind,key,number,once,digest,data))
        except sqlite3.IntegrityError as error:
            raise Conflict(f'{kind}/{key} or its physical claim is already sealed') from error
        return body

    def content_history(self,lot,after,limit):
        order=self.db.execute(f'''SELECT {_COLUMNS} FROM lab_log
             WHERE lot=? AND generation>? ORDER BY generation LIMIT ?''',(lot,after,limit))
        report=[]
        for record in order:
            row=decode(record)
            report.append({'collection':row.kind,'id':row.id,'generation':row.generation,'fingerprint':row.digest})
        return report


def inventory(ledger,lot):
    return {'lot':lot,'generation':ledger.revision(lot),
            'record_ids':{kind:[row['id'] for row in ledger.list(lot,kind)] for kind in sorted(RECORDS)}}


def kind_sizes(ledger,lot):
    rows=ledger.db.execute('''SELECT kind,COUNT(*),COALESCE(SUM(LENGTH(payload)),0),MAX(generation)
                              FROM lab_log WHERE lot=? GROUP BY kind ORDER BY kind''',(lot,)).fetchall()
    return {'lot':lot,'entries':[
        {'collection':kind,'stored':count,'characters':size,'latest':number} for kind,count,size,number in rows
    ]}


def stored_record(ledger,lot,collection,key):
    if collection not in RECORDS:
        raise ValueError('unsupported journal collection')
    row=ledger.db.execute(f'SELECT {_COLUMNS} FROM lab_log WHERE lot=? AND kind=? AND id=?',
                          (lot,collection,key)).fetchone()
    if row is None:
        raise Unknown(f'{collection}/{key} is not recorded for {lot}')
    entry=decode(row)
    return {'collection':entry.kind,'id':entry.id,'generation':entry.generation,
            'fingerprint':entry.digest,'data':entry.content}


def verify_generation(ledger,lot,expected):
    current=ledger.revision(lot)
    rows=ledger.content_history(lot,max(0,expected-1),1) if expected else []
    candidate=rows[0] if rows and rows[0]['generation']==expected else None
    return {'lot':lot,'requested':expected,'current':current,'recorded':candidate,
            'at_head':expected==current}


def association(session,lot,left,right):
    """Fetch comparable historic revisions from one consistent read transaction."""
    selection=[]
    for entry in (left,right):
        item=stored_record(session,lot,entry['collection'],entry['key'])
        selection.append({k:v for k,v in item.items() if k!='data'})
    a,b=selection
    return {'lot':lot,'entries':selection,'generation_delta':b['generation']-a['generation'],
            'same_record':a['fingerprint']==b['fingerprint']}
