/**
 * Интеллектуальное сопоставление строк бумажного журнала со списком группы из системы вуза.
 * Обрабатывает:
 *  - опечатки/неточности рукописных ФИО (расстояние Левенштейна + совпадение фамилии/инициалов)
 *  - выбывших/отчисленных студентов (есть на бумаге, нет в актуальной ведомости вуза)
 *  - новых/переведённых студентов (есть в ведомости вуза, ещё нет в бумажном журнале)
 *  - сдвинутый/разный порядок строк между бумагой и ЭИОС
 */

function normalizeName(str) {
  return String(str || '')
    .toLowerCase()
    .replace(/ё/g, 'е')
    .replace(/[^а-яa-z0-9\s]/g, ' ')
    .replace(/\s+/g, ' ')
    .trim();
}

function levenshtein(a, b) {
  const s = a || '';
  const t = b || '';
  if (s === t) return 0;
  if (!s.length) return t.length;
  if (!t.length) return s.length;

  const dp = Array.from({ length: s.length + 1 }, () => new Array(t.length + 1).fill(0));
  for (let i = 0; i <= s.length; i++) dp[i][0] = i;
  for (let j = 0; j <= t.length; j++) dp[0][j] = j;

  for (let i = 1; i <= s.length; i++) {
    for (let j = 1; j <= t.length; j++) {
      const cost = s[i - 1] === t[j - 1] ? 0 : 1;
      dp[i][j] = Math.min(
        dp[i - 1][j] + 1,
        dp[i][j - 1] + 1,
        dp[i - 1][j - 1] + cost
      );
    }
  }
  return dp[s.length][t.length];
}

function nameSimilarity(rawA, rawB) {
  const a = normalizeName(rawA);
  const b = normalizeName(rawB);
  if (!a || !b) return 0;
  if (a === b) return 1.0;

  const tokensA = a.split(' ');
  const tokensB = b.split(' ');
  const surnameA = tokensA[0] || '';
  const surnameB = tokensB[0] || '';

  const maxSurnameLen = Math.max(surnameA.length, surnameB.length, 1);
  const surnameSim = 1 - levenshtein(surnameA, surnameB) / maxSurnameLen;

  // Проверка инициалов (например "Иванов И.П." vs "Иванов Иван Петрович")
  let initialBonus = 0;
  if (tokensA.length > 1 && tokensB.length > 1) {
    const firstA = tokensA[1][0];
    const firstB = tokensB[1][0];
    if (firstA && firstB && firstA === firstB) {
      initialBonus = 0.15;
    } else if (firstA && firstB && firstA !== firstB) {
      initialBonus = -0.15;
    }
  }

  const maxFullLen = Math.max(a.length, b.length, 1);
  const fullSim = 1 - levenshtein(a, b) / maxFullLen;

  return Math.max(0, Math.min(1, Math.max(fullSim, surnameSim * 0.85 + initialBonus)));
}

/**
 * Сопоставляет распознанные строки бумажного журнала с актуальным списком группы ЭИОС.
 * @param {Array<{order:number, studentId:string, fullName:string, status?:string}>} roster
 * @param {Array<{paperRow:number, recognizedName:string, cells:Array, rowBbox?:Array}>} paperRows
 */
function matchRosterToPaper(roster, paperRows) {
  const usedPaperIndices = new Set();
  const matchedEntries = [];

  // 1. Для каждого студента в системе вуза ищем наилучшую строку на бумаге
  const candidatePairs = [];
  roster.forEach((student, rIdx) => {
    paperRows.forEach((pRow, pIdx) => {
      const sim = nameSimilarity(student.fullName, pRow.recognizedName);
      if (sim >= 0.58) {
        candidatePairs.push({ rIdx, pIdx, sim });
      }
    });
  });

  // Жадное сопоставление по убыванию схожести (1-к-1)
  candidatePairs.sort((a, b) => b.sim - a.sim);
  const rosterToPaper = new Map();
  for (const pair of candidatePairs) {
    if (!rosterToPaper.has(pair.rIdx) && !usedPaperIndices.has(pair.pIdx)) {
      rosterToPaper.set(pair.rIdx, { pIdx: pair.pIdx, sim: pair.sim });
      usedPaperIndices.add(pair.pIdx);
    }
  }

  // Fallback: если имена были обезличены (ФЗ-152) и recognizedName пустое/маскированное ("Строка #N"),
  // сопоставляем строго по номеру строки (1-based) для оставшихся записей
  const isAnonymizedPaper = paperRows.length > 0 && paperRows.every(
    (p) => !p.recognizedName || /^строка\s*#?\d+$/i.test(String(p.recognizedName).trim())
  );

  if (isAnonymizedPaper) {
    roster.forEach((student, rIdx) => {
      if (!rosterToPaper.has(rIdx) && rIdx < paperRows.length && !usedPaperIndices.has(rIdx)) {
        rosterToPaper.set(rIdx, { pIdx: rIdx, sim: 0.95, byPosition: true });
        usedPaperIndices.add(rIdx);
      }
    });
  }

  // 2. Формируем итоговые строки в точном порядке системы вуза (ЭИОС)
  let reorderedCount = 0;
  let newInEiosCount = 0;
  let droppedOnPaperCount = 0;

  roster.forEach((student, rIdx) => {
    const match = rosterToPaper.get(rIdx);
    if (match) {
      const pRow = paperRows[match.pIdx];
      const expectedOrder = rIdx + 1;
      const reordered = pRow.paperRow !== expectedOrder;
      if (reordered) reorderedCount++;

      let matchStatus = 'matched';
      let matchNote = match.byPosition
        ? 'Сопоставлено по номеру строки (режим обезличивания ФИО ФЗ-152)'
        : reordered
          ? `Переставлена строка: на бумаге №${pRow.paperRow} → в ЭИОС №${expectedOrder}`
          : 'Точное совпадение со списком группы';

      if (reordered) matchStatus = 'reordered';

      matchedEntries.push({
        eiosOrder: expectedOrder,
        studentId: student.studentId || `ST-${String(expectedOrder).padStart(3, '0')}`,
        fullName: student.fullName,
        eiosStatus: student.status || 'active',
        paperRow: pRow.paperRow,
        recognizedName: pRow.recognizedName,
        matchStatus,
        matchConfidence: Number(match.sim.toFixed(2)),
        matchNote,
        rowBbox: pRow.rowBbox || null,
        cells: pRow.cells.map((c) => ({ ...c }))
      });
    } else {
      newInEiosCount++;
      // Студент есть в ЭИОС (переведённый/новый), но отсутствует на бумажном листе
      const sampleColumns = paperRows[0] ? paperRows[0].cells : [];
      matchedEntries.push({
        eiosOrder: rIdx + 1,
        studentId: student.studentId || `ST-${String(rIdx + 1).padStart(3, '0')}`,
        fullName: student.fullName,
        eiosStatus: 'transferred_in',
        paperRow: null,
        recognizedName: '',
        matchStatus: 'new_in_eios',
        matchConfidence: 0,
        matchNote: 'Новый/переведённый студент: есть в списке вуза, отсутствует на листе журнала',
        rowBbox: null,
        cells: sampleColumns.map((col, idx) => ({
          colIndex: idx,
          columnLabel: col.columnLabel,
          rawValue: '',
          value: '',
          confidence: 0.4,
          flagged: true,
          alternatives: ['н', '0'],
          edited: false,
          bbox: null,
          reason: 'Студент отсутствует в бумажном журнале — проверьте вручную'
        }))
      });
    }
  });

  // 3. Выбывшие/отчисленные: строки, оставшиеся на бумаге, но отсутствующие в актуальном списке ЭИОС
  const droppedRows = [];
  paperRows.forEach((pRow, pIdx) => {
    if (!usedPaperIndices.has(pIdx)) {
      droppedOnPaperCount++;
      droppedRows.push({
        paperRow: pRow.paperRow,
        recognizedName: pRow.recognizedName || `Строка #${pRow.paperRow}`,
        matchStatus: 'dropped_from_eios',
        matchNote: 'Выбывший/отчисленный студент: есть на бумаге, отсутствует в актуальном списке вуза (исключён из экспорта)',
        cells: pRow.cells
      });
    }
  });

  return {
    rows: matchedEntries,
    droppedRows,
    summary: {
      totalInEios: roster.length,
      totalOnPaper: paperRows.length,
      matchedCount: rosterToPaper.size,
      reorderedCount,
      newInEiosCount,
      droppedOnPaperCount
    }
  };
}

module.exports = {
  normalizeName,
  levenshtein,
  nameSimilarity,
  matchRosterToPaper
};
