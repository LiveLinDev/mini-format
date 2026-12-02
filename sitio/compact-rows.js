(function (root) {
  'use strict';

  const VERSION = '2.0-compact-rows';

  function clone(v) {
    return JSON.parse(JSON.stringify(v));
  }

  function unwrapFences(text) {
    let body = String(text == null ? '' : text);
    const changes = [];
    if (body.charCodeAt(0) === 0xFEFF) {
      body = body.slice(1);
      changes.push('stripped UTF-8 BOM');
    }
    if (body.includes('\r')) {
      body = body.replace(/\r\n/g, '\n').replace(/\r/g, '\n');
      changes.push('normalized CRLF to LF');
    }
    const trimmed = body.replace(/^\n+|\n+$/g, '');
    const fence = trimmed.match(/^```(?:mini|text|txt)?[ \t]*\n([\s\S]*?)\n```$/i);
    if (fence) {
      body = fence[1];
      changes.push('removed Markdown code fence');
    }
    return { text: body, changes };
  }

  function fieldType(rawType) {
    if (rawType === 'str' || rawType === 'string') return 'string';
    if (rawType === 'int' || rawType === 'integer') return 'integer';
    if (rawType === 'float' || rawType === 'number' || rawType === 'decimal') return 'number';
    if (rawType === 'bool' || rawType === 'boolean') return 'boolean';
    if (rawType === 'enum') return 'enum';
    if (rawType === 'date') return 'date';
    return 'string';
  }

  function normalizeContract(raw) {
    if (!raw || typeof raw !== 'object') {
      throw new Error('D_CONTRACT: contract object is required');
    }
    const prefix = String(raw.prefix || 'data');
    const name = String(raw.name || prefix);
    const domain = String(raw.domain || '');
    const recordsKey = String(raw.records_key || 'records');
    let cols = [];

    if (Array.isArray(raw.columns)) {
      cols = raw.columns.map(c => clone(c));
    } else if (Array.isArray(raw.core) || Array.isArray(raw.extensions)) {
      cols = [...(raw.core || []), ...(raw.extensions || [])].map(c => clone(c));
    } else if (raw.schema && raw.schema.items && Array.isArray(raw.schema.items.fields)) {
      cols = raw.schema.items.fields.map(f => ({
        name: f.name,
        type: f.schema ? f.schema.type : 'string',
        optional: Boolean(f.optional),
        nullable: Boolean(f.schema && f.schema.nullable),
        values: f.values || (f.schema && f.schema.enum),
        min: f.min !== undefined ? f.min : (f.schema ? f.schema.minimum : undefined),
        max: f.max !== undefined ? f.max : (f.schema ? f.schema.maximum : undefined),
        trailing: Boolean(f.trailing),
        desc: f.desc || '',
      }));
    } else if (raw.properties && typeof raw.properties === 'object') {
      const req = new Set(Array.isArray(raw.required) ? raw.required : []);
      cols = Object.entries(raw.properties).map(([k, p]) => ({
        name: k,
        type: p.enum ? 'enum' : (p.format === 'date' ? 'date' : (p.type || 'string')),
        values: p.enum,
        min: p.minimum,
        max: p.maximum,
        optional: req.size ? !req.has(k) : false,
        desc: p.description || '',
      }));
    }

    const lastTextField = raw.last_text_field || (() => {
      const tagged = cols.find(c => c.trailing);
      if (tagged) return tagged.name;
      for (let i = cols.length - 1; i >= 0; i--) {
        if (fieldType(cols[i].type) === 'string' && !cols[i].values) return cols[i].name;
      }
      return cols.length ? cols[cols.length - 1].name : null;
    })();

    const ordered = [];
    let tailCol = null;
    for (const c of cols) {
      const norm = {
        name: c.name,
        type: fieldType(c.type),
        rawType: c.type || 'string',
        values: Array.isArray(c.values) ? c.values.slice() : null,
        min: c.min !== undefined && c.min !== null ? Number(c.min) : null,
        max: c.max !== undefined && c.max !== null ? Number(c.max) : null,
        optional: Boolean(c.optional),
        nullable: Boolean(c.nullable),
        unique: Boolean(c.unique),
        desc: c.desc || '',
      };
      if (c.name === lastTextField && norm.type === 'string' && !norm.values && !tailCol) {
        norm.trailing = true;
        tailCol = norm;
      } else {
        norm.trailing = false;
        ordered.push(norm);
      }
    }
    if (tailCol) ordered.push(tailCol);
    else if (ordered.length) ordered[ordered.length - 1].trailing = (ordered[ordered.length - 1].type === 'string');

    return {
      profile: 'compact-rows',
      prefix,
      name,
      domain,
      records_key: recordsKey,
      last_text_field: ordered.length ? ordered[ordered.length - 1].name : null,
      columns: ordered,
      original_order: cols.map(c => c.name),
      expected_records: typeof raw.expected_records === 'number' ? raw.expected_records : null,
      raw,
    };
  }

  function fromJsonSchema(schema, opts) {
    const prefix = (opts && opts.prefix) || 'data';
    const copy = clone(schema);
    copy.prefix = prefix;
    copy.name = copy.title || prefix;
    if (opts && opts.last_text_field) copy.last_text_field = opts.last_text_field;
    return normalizeContract(copy);
  }

  function isBareText(val, isTail) {
    if (typeof val !== 'string' || !val.length) return false;
    if (val !== val.replace(/^[ \t]+|[ \t]+$/g, '')) return false;
    if (val[0] === '"' || val[0] === '\uFEFF') return false;
    if (val === '?' || val === '~') return false;
    for (let i = 0; i < val.length; i++) {
      if (val.charCodeAt(i) < 32) return false;
    }
    if (!isTail && (val[0] === '[' || val[0] === '{' || val.includes(' ') || val.includes('\t'))) {
      return false;
    }
    return true;
  }

  function encodeCell(val, col) {
    if (val === undefined) {
      if (col.optional) return '?';
      throw new Error(`D_REQUIRED: missing required field ${col.name}`);
    }
    if (val === null) {
      if (col.nullable || col.optional) return '~';
      throw new Error(`D_TYPE: null is not allowed in ${col.name}`);
    }
    if (col.type === 'integer') {
      if (typeof val !== 'number' || !Number.isInteger(val)) {
        throw new Error(`D_TYPE: field ${col.name} expects integer`);
      }
      if (col.min !== null && val < col.min) throw new Error(`D_RANGE: ${col.name} < ${col.min}`);
      if (col.max !== null && val > col.max) throw new Error(`D_RANGE: ${col.name} > ${col.max}`);
      return String(val);
    }
    if (col.type === 'number') {
      if (typeof val !== 'number' || !Number.isFinite(val)) {
        throw new Error(`D_TYPE: field ${col.name} expects number`);
      }
      if (col.min !== null && val < col.min) throw new Error(`D_RANGE: ${col.name} < ${col.min}`);
      if (col.max !== null && val > col.max) throw new Error(`D_RANGE: ${col.name} > ${col.max}`);
      return String(val);
    }
    if (col.type === 'boolean') {
      if (typeof val !== 'boolean') throw new Error(`D_TYPE: field ${col.name} expects boolean`);
      return val ? 'true' : 'false';
    }
    if (col.type === 'enum') {
      const s = String(val);
      if (col.values && !col.values.includes(s)) {
        throw new Error(`D_ENUM: value '${s}' not in [${col.values.join(', ')}]`);
      }
      return isBareText(s, col.trailing) ? s : JSON.stringify(s);
    }
    const s = String(val);
    if (col.type === 'date' && !/^\d{4}-\d{2}-\d{2}$/.test(s)) {
      throw new Error(`D_TYPE: field ${col.name} expects YYYY-MM-DD date`);
    }
    return isBareText(s, col.trailing) ? s : JSON.stringify(s);
  }

  function decodeCell(cell, col, lineNo) {
    if (!cell.length) {
      return { error: { code: 'D_VALUE', line: lineNo, field: col.name, message: `empty value for ${col.name}; use "" for empty text` } };
    }
    if (cell === '?') {
      if (col.optional) return { omitted: true };
      return { error: { code: 'D_REQUIRED', line: lineNo, field: col.name, message: `missing required field ${col.name}` } };
    }
    if (cell === '~') {
      if (col.nullable || col.optional) return { value: null };
      return { error: { code: 'D_TYPE', line: lineNo, field: col.name, message: `null not allowed in ${col.name}` } };
    }
    if (col.type === 'integer') {
      if (!/^-?\d+$/.test(cell)) {
        return { error: { code: 'D_TYPE', line: lineNo, field: col.name, message: `expected integer for ${col.name}, got '${cell}'` } };
      }
      const n = Number(cell);
      if (!Number.isSafeInteger(n)) {
        return { error: { code: 'D_TYPE', line: lineNo, field: col.name, message: `invalid integer for ${col.name}` } };
      }
      if ((col.min !== null && n < col.min) || (col.max !== null && n > col.max)) {
        return { error: { code: 'D_RANGE', line: lineNo, field: col.name, message: `${col.name}=${n} out of range [${col.min ?? '-inf'}, ${col.max ?? '+inf'}]` } };
      }
      return { value: n };
    }
    if (col.type === 'number') {
      if (!/^-?\d+(?:\.\d+)?$/.test(cell)) {
        return { error: { code: 'D_TYPE', line: lineNo, field: col.name, message: `expected number for ${col.name}, got '${cell}'` } };
      }
      const n = Number(cell);
      if ((col.min !== null && n < col.min) || (col.max !== null && n > col.max)) {
        return { error: { code: 'D_RANGE', line: lineNo, field: col.name, message: `${col.name}=${n} out of range` } };
      }
      return { value: n };
    }
    if (col.type === 'boolean') {
      if (cell === 'true' || cell === '1') return { value: true };
      if (cell === 'false' || cell === '0') return { value: false };
      return { error: { code: 'D_TYPE', line: lineNo, field: col.name, message: `expected true/false for ${col.name}, got '${cell}'` } };
    }

    let strVal = cell;
    if (cell[0] === '"') {
      try {
        const parsed = JSON.parse(cell);
        if (typeof parsed !== 'string') {
          return { error: { code: 'D_VALUE', line: lineNo, field: col.name, message: `expected JSON string in ${col.name}` } };
        }
        strVal = parsed;
      } catch (e) {
        return { error: { code: 'D_ESCAPE', line: lineNo, field: col.name, message: `malformed JSON string in ${col.name}: ${e.message}` } };
      }
    } else if (!col.trailing && /[\s]/.test(cell)) {
      return { error: { code: 'D_VALUE', line: lineNo, field: col.name, message: `unquoted space in non-trailing column ${col.name}` } };
    }

    if (col.type === 'enum' && col.values && !col.values.includes(strVal)) {
      return { error: { code: 'D_ENUM', line: lineNo, field: col.name, message: `'${strVal}' not in allowed values [${col.values.join(', ')}]` } };
    }
    if (col.type === 'date' && !/^\d{4}-\d{2}-\d{2}$/.test(strVal)) {
      return { error: { code: 'D_TYPE', line: lineNo, field: col.name, message: `invalid date '${strVal}' in ${col.name}` } };
    }
    return { value: strVal };
  }

  function splitCompactLine(line, colCount) {
    const cells = [];
    let i = 0;
    const len = line.length;
    for (let c = 0; c < colCount - 1; c++) {
      while (i < len && (line[i] === ' ' || line[i] === '\t')) i++;
      if (i >= len) return { ok: false, cells, reason: 'arity' };
      if (line[i] === '"') {
        let j = i + 1;
        let esc = false;
        let closed = false;
        while (j < len) {
          const ch = line[j];
          if (esc) { esc = false; }
          else if (ch === '\\') { esc = true; }
          else if (ch === '"') { closed = true; j++; break; }
          j++;
        }
        if (!closed) return { ok: false, cells, reason: 'unclosed_quote' };
        if (j < len && line[j] !== ' ' && line[j] !== '\t') return { ok: false, cells, reason: 'missing_space' };
        cells.push(line.slice(i, j));
        i = j;
      } else {
        const start = i;
        while (i < len && line[i] !== ' ' && line[i] !== '\t') i++;
        cells.push(line.slice(start, i));
      }
    }
    while (i < len && (line[i] === ' ' || line[i] === '\t')) i++;
    if (i >= len) return { ok: false, cells, reason: 'missing_tail' };
    cells.push(line.slice(i));
    return { ok: true, cells };
  }

  function formatError(err) {
    return `${err.code} line ${err.line} [${err.field || '$'}]: ${err.message}`;
  }

  function parse(text, rawContract, opts) {
    const c = rawContract && rawContract.profile === 'compact-rows' ? rawContract : normalizeContract(rawContract);
    const strict = !opts || opts.strict !== false;
    const expected = (opts && typeof opts.expectedRecords === 'number')
      ? opts.expectedRecords
      : c.expected_records;
    const rawText = String(text == null ? '' : text);
    const errors = [];

    if (rawText.charCodeAt(0) === 0xFEFF || rawText.includes('\r') || /^\s*```/.test(rawText)) {
      errors.push({ code: 'D_ENVELOPE', line: 1, field: '$', message: 'normalize BOM/CRLF/Markdown fences before final acceptance' });
    }
    const clean = unwrapFences(rawText).text;
    const rawLines = clean.split('\n');
    const records = [];
    const recordLines = [];
    const seenUnique = {};
    for (const col of c.columns) {
      if (col.unique) seenUnique[col.name] = new Set();
    }

    let nonEmptyCount = 0;
    for (let idx = 0; idx < rawLines.length; idx++) {
      const lineNo = idx + 1;
      const line = rawLines[idx].replace(/^[ \t]+|[ \t]+$/g, '');
      if (!line) continue;
      nonEmptyCount++;

      // Guard against legacy header accidentally pasted
      if (/^[A-Za-z][A-Za-z0-9_-]*\|(?:v=\d+\|)?n=\d+/.test(line)) {
        errors.push({ code: 'D_LEGACY_HEADER', line: lineNo, field: '$', message: 'compact-rows uses no header line and no pipe (|) delimiter' });
        continue;
      }

      const split = splitCompactLine(line, c.columns.length);
      if (!split.ok) {
        const missingCol = c.columns[split.cells.length] ? c.columns[split.cells.length].name : '$';
        errors.push({
          code: 'D_ARITY',
          line: lineNo,
          field: missingCol,
          message: `expected ${c.columns.length} columns (${c.columns.map(x => x.name).join(' ')}), failed at '${missingCol}'`,
        });
        continue;
      }

      const rec = {};
      let rowErr = null;
      for (let k = 0; k < c.columns.length; k++) {
        const col = c.columns[k];
        const decoded = decodeCell(split.cells[k], col, lineNo);
        if (decoded.error) {
          rowErr = decoded.error;
          break;
        }
        if (!decoded.omitted) {
          if (col.unique) {
            const key = String(decoded.value);
            if (seenUnique[col.name].has(key)) {
              rowErr = { code: 'D_UNIQUE', line: lineNo, field: col.name, message: `duplicate unique value '${key}'` };
              break;
            }
          }
          rec[col.name] = decoded.value;
        }
      }
      if (rowErr) {
        errors.push(rowErr);
        continue;
      }
      for (const col of c.columns) {
        if (col.unique && rec[col.name] !== undefined) {
          seenUnique[col.name].add(String(rec[col.name]));
        }
      }
      // Restore original field order if contract provided one
      const orderedRec = {};
      for (const name of (c.original_order.length ? c.original_order : c.columns.map(x => x.name))) {
        if (Object.prototype.hasOwnProperty.call(rec, name)) orderedRec[name] = rec[name];
      }
      records.push(orderedRec);
      recordLines.push(lineNo);
    }

    if (typeof expected === 'number' && records.length !== expected) {
      errors.push({
        code: 'D_EXPECTED_COUNT',
        line: 0,
        field: '$',
        message: `expected ${expected} complete valid rows, received ${records.length}`,
      });
    }

    if (strict && errors.length) {
      const err = new Error(errors.map(formatError).join('\n'));
      err.errors = errors;
      throw err;
    }

    return {
      ok: errors.length === 0,
      profile: 'compact-rows',
      prefix: c.prefix,
      records,
      recordLines,
      totalLines: nonEmptyCount,
      errors: errors.map(e => Object.assign(e, { toString: () => formatError(e) })),
      diagnostics() {
        const invalidLines = Array.from(new Set(errors.map(e => e.line).filter(n => n > 0)));
        return { ok: errors.length === 0, valid_records: records.length, invalid_lines: invalidLines, errors };
      },
      canonical() {
        const out = { prefix: c.prefix, profile: 'compact-rows', rows: records.length };
        out[c.records_key || 'records'] = records;
        return out;
      },
    };
  }

  function dumps(objOrArray, rawContract) {
    const c = rawContract && rawContract.profile === 'compact-rows' ? rawContract : normalizeContract(rawContract);
    const list = Array.isArray(objOrArray)
      ? objOrArray
      : (objOrArray && Array.isArray(objOrArray[c.records_key || 'records']) ? objOrArray[c.records_key || 'records']
        : (objOrArray && Array.isArray(objOrArray.records) ? objOrArray.records
          : (objOrArray && Array.isArray(objOrArray.tickets) ? objOrArray.tickets : [])));
    return list.map(rec => c.columns.map(col => encodeCell(rec[col.name], col)).join(' ')).join('\n');
  }

  function repair(text, rawContract) {
    const unwrapped = unwrapFences(text);
    return {
      ok: true,
      text: unwrapped.text,
      changes: unwrapped.changes,
      parsed: parse(unwrapped.text, rawContract, { strict: false }),
    };
  }

  function signature(rawContract) {
    const c = rawContract && rawContract.profile === 'compact-rows' ? rawContract : normalizeContract(rawContract);
    return `${c.prefix} · compact-rows (${c.columns.map(col => `${col.name}:${col.type}${col.trailing ? '*' : ''}`).join(' ')})`;
  }

  function specBlock(rawContract, lang, exampleText, expectedRecords) {
    const c = rawContract && rawContract.profile === 'compact-rows' ? rawContract : normalizeContract(rawContract);
    const cols = c.columns;
    const tail = cols.length ? cols[cols.length - 1] : { name: 'text', type: 'string' };
    const names = cols.map(x => x.name).join(' ');
    const nText = typeof expectedRecords === 'number' ? String(expectedRecords) : (c.expected_records || 'N');
    const types = cols.map(col => {
      let d = col.type;
      if (col.type === 'enum' && col.values) d = `enum(${col.values.join('|')})`;
      else if ((col.type === 'integer' || col.type === 'number') && (col.min !== null || col.max !== null)) {
        d = `${col.type}[${col.min ?? ''}..${col.max ?? ''}]`;
      }
      return `${col.name}:${d}${col.trailing ? '(trailing)' : ''}`;
    }).join(', ');
    let out;
    if (lang === 'es') {
      out = `Emite ${nText} filas en orden, una por línea, sin cabecera ni delimitador |.\n` +
        `Columnas separadas por un espacio: ${names}. ${tail.name} va al final y toma el resto de la línea.\n` +
        `Reglas: ${types}.\n` +
        `Usa comillas JSON solo si un campo previo tiene espacios o si texto es vacío/comilla/control.`;
    } else {
      out = `Emit ${nText} rows in order, one per line, without header or pipe delimiter.\n` +
        `Space-separated columns: ${names}. ${tail.name} goes last and takes the rest of the line.\n` +
        `Types: ${types}.\n` +
        `Use JSON strings only if an earlier field has spaces or text is empty/quoted/control.`;
    }
    if (exampleText) {
      out += (lang === 'es' ? '\nEjemplo:\n' : '\nExample:\n') + exampleText.trim();
    }
    return out;
  }

  function extractDocument(text) {
    let body = String(text == null ? '' : text).replace(/\r\n/g, '\n').replace(/\r/g, '\n');
    if (body.charCodeAt(0) === 0xFEFF) body = body.slice(1);
    const fence = body.match(/```(?:mini|text|txt)?[ \t]*\n([\s\S]*?)\n```/i);
    if (fence) return fence[1].replace(/^\n+|\n+$/g, '');
    return body.replace(/^\n+|\n+$/g, '');
  }

  function repairRequest(text, rawContract, lang, opts) {
    const c = rawContract && rawContract.profile === 'compact-rows' ? rawContract : normalizeContract(rawContract);
    const doc = parse(text, c, { strict: false });
    const lineErrors = doc.errors.filter(e => e.line > 0);
    const lines = Array.from(new Set(lineErrors.map(e => e.line))).sort((a, b) => a - b);
    const rawLines = extractDocument(text).split('\n');
    const details = lineErrors.map(e => `line ${e.line} [${e.field}]: ${e.code} (${e.message}) — got: ${rawLines[e.line - 1] || ''}`).join('\n');
    const cols = c.columns.map(x => x.name).join(' ');
    const user = (lang === 'es'
      ? `Corrige solo las líneas inválidas (${lines.join(', ')}) del lote .mini compact-rows (${cols}). Devuelve un objeto JSON {"<linea>": "<fila compact-rows corregida>"}. No repitas las filas válidas.\n\nErrores:\n${details}`
      : `Fix only the invalid lines (${lines.join(', ')}) in the .mini compact-rows batch (${cols}). Return a JSON object {"<line>": "<corrected compact-rows line>"}. Do not repeat valid rows.\n\nErrors:\n${details}`);
    return {
      needed: lines.length > 0,
      lines,
      errors: lineErrors,
      user,
      max_tokens_hint: Math.max(40, lines.length * 36),
    };
  }

  function mergeRepair(beforeText, replyText, rawContract, req) {
    const c = rawContract && rawContract.profile === 'compact-rows' ? rawContract : normalizeContract(rawContract);
    const baseLines = extractDocument(beforeText).split('\n');
    const targetLines = (req && Array.isArray(req.lines)) ? req.lines : [];
    const cleaned = extractDocument(replyText);
    let mapping = {};
    try {
      const obj = JSON.parse(cleaned);
      if (obj && typeof obj === 'object' && !Array.isArray(obj)) {
        mapping = obj;
      } else if (Array.isArray(obj)) {
        obj.forEach((v, idx) => { if (targetLines[idx]) mapping[String(targetLines[idx])] = String(v); });
      }
    } catch (e) {
      const replyLines = cleaned.split('\n').map(l => l.trim()).filter(Boolean);
      replyLines.forEach((l, idx) => { if (targetLines[idx]) mapping[String(targetLines[idx])] = l; });
    }
    const replaced = [];
    const unresolved = [];
    for (const lineNo of targetLines) {
      const cand = mapping[String(lineNo)];
      if (typeof cand !== 'string') {
        unresolved.push(lineNo);
        continue;
      }
      const checked = parse(cand, c, { strict: false });
      if (checked.errors.length === 0 && checked.records.length === 1) {
        baseLines[lineNo - 1] = cand.trim();
        replaced.push(lineNo);
      } else {
        unresolved.push(lineNo);
      }
    }
    const nextText = baseLines.join('\n');
    const doc = parse(nextText, c, { strict: false });
    return {
      ok: unresolved.length === 0 && doc.errors.length === 0,
      text: nextText,
      replaced,
      unresolved,
      document: doc,
    };
  }

  const api = {
    VERSION,
    normalizeContract,
    fromJsonSchema,
    parse,
    dumps,
    repair,
    extractDocument,
    repairRequest,
    mergeRepair,
    signature,
    specBlock,
    unwrapFences,
  };

  if (typeof module !== 'undefined' && module.exports) {
    module.exports = api;
  }
  root.MINI_ROWS = api;
})(typeof window !== 'undefined' ? window : globalThis);
