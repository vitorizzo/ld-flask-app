"""Validate board definitions independently from holiday order workflow."""
import hashlib
import json
from tools.supplier_board_sections import rich_text
from models import HolidayOrderSection


def column_revision(columns):
    values = [dict(id=c.id,name=c.name,order_index=c.order_index,is_terminal=c.is_terminal)
              for c in sorted(columns,key=lambda c:c.id)]
    return hashlib.sha256(json.dumps(values,sort_keys=True).encode()).hexdigest()


def validate_columns(payload, columns, occupied):
    rows = payload.get('columns')
    if not isinstance(rows,list) or not 1 <= len(rows) <= 50:
        raise ValueError('Mantieni da 1 a 50 colonne.')
    normalized=[];ids=set();names=set();existing={c.id for c in columns}
    for index,row in enumerate(rows):
        if not isinstance(row,dict): raise ValueError('Colonna non valida.')
        column_id=row.get('id');name=row.get('name');terminal=row.get('is_terminal')
        if column_id is not None:
            if type(column_id) is not int or column_id not in existing or column_id in ids:
                raise ValueError('Identificativo colonna non valido o duplicato.')
            ids.add(column_id)
        if not isinstance(name,str) or not name.strip() or len(name.strip())>64:
            raise ValueError('Inserisci un nome colonna di massimo 64 caratteri.')
        name=name.strip()
        if name.casefold() in names: raise ValueError('I nomi delle colonne devono essere diversi.')
        if type(terminal) is not bool: raise ValueError('Stato finale non valido.')
        names.add(name.casefold());normalized.append(dict(id=column_id,name=name,is_terminal=terminal,order_index=index))
    deleted=payload.get('deleted_ids',[])
    if not isinstance(deleted,list) or any(type(i) is not int for i in deleted) or len(set(deleted))!=len(deleted) or set(deleted)!=existing-ids:
        raise ValueError('Indica esplicitamente le colonne da eliminare.')
    if set(deleted)&occupied: raise ValueError('Sposta prima tutti gli ordini, anche archiviati, dalle colonne da eliminare.')
    return normalized,deleted


def section_texts(payload):
    if 'sections' not in payload: return None
    sections=payload['sections']
    if not isinstance(sections,dict) or len(sections)>100: raise ValueError('Sezioni non valide.')
    valid={row.id for row in HolidayOrderSection.query.all()}
    result={}
    for key,value in sections.items():
        if not isinstance(key,str) or not key.isascii() or not key.isdecimal() or len(key)>10 or str(int(key))!=key or int(key) not in valid:
            raise ValueError('Sezione non disponibile. Aggiorna la bacheca.')
        result[int(key)]=rich_text(value)[0]
    return result
