/**
 * Модуль расчёта модульно-рейтинговой системы (МРС), статистики точности распознавания
 * и выявления студентов в «зоне риска» для персонализированной обратной связи.
 */

const ABSENCE_TOKENS = new Set(['н', 'нб', 'н/б', 'о', 'abs', 'n']);
const EXCUSED_TOKENS = new Set(['б', 'у', 'ув', 'спр', 'б/л']);

function parseCellValue(raw) {
  const cleaned = String(raw == null ? '' : raw).trim().toLowerCase().replace(',', '.');
  if (!cleaned || cleaned === '-' || cleaned === '—') {
    return { type: 'empty', numeric: null, display: '' };
  }
  if (ABSENCE_TOKENS.has(cleaned)) {
    return { type: 'absent', numeric: 0, display: 'н' };
  }
  if (EXCUSED_TOKENS.has(cleaned)) {
    return { type: 'excused', numeric: null, display: 'б' };
  }
  if (cleaned === 'з' || cleaned === 'зач' || cleaned === 'зачет' || cleaned === 'зачёт' || cleaned === '+') {
    return { type: 'pass', numeric: 1, display: 'зач' };
  }
  if (cleaned === 'нз' || cleaned === 'незач') {
    return { type: 'fail', numeric: 0, display: 'н/з' };
  }
  const num = Number(cleaned);
  if (!Number.isNaN(num) && Number.isFinite(num)) {
    return { type: 'number', numeric: num, display: String(num) };
  }
  return { type: 'unknown', numeric: null, display: String(raw).trim() };
}

function computeAnalytics(scanData, settings = {}) {
  const confidenceThreshold = Number(settings.confidenceThreshold ?? 0.85);
  const scaleType = settings.scaleType || 'mrs_30';
  const maxScore = Number(settings.maxScore ?? (scaleType === 'five_point' ? 5 : scaleType === 'mrs_100' ? 100 : 30));
  const riskThresholdPct = Number(settings.riskThresholdPct ?? 60);
  const absencePenalty = settings.absenceCountsAsZero !== false;

  const rows = Array.isArray(scanData.rows) ? scanData.rows : [];
  let totalCells = 0;
  let flaggedCells = 0;
  let editedCells = 0;
  let highConfidenceCells = 0;
  let totalAbsences = 0;

  const studentStats = [];
  const riskStudents = [];

  for (const row of rows) {
    let sumScore = 0;
    let numericCount = 0;
    let absences = 0;
    let excused = 0;
    let rowFlagged = 0;

    for (const cell of row.cells || []) {
      totalCells++;
      const isLowConf = Number(cell.confidence ?? 1) < confidenceThreshold && !cell.edited;
      cell.flagged = Boolean(isLowConf || cell.forceFlag);

      if (cell.flagged) {
        flaggedCells++;
        rowFlagged++;
      }
      if (cell.edited) editedCells++;
      if (Number(cell.confidence ?? 1) >= confidenceThreshold || cell.edited) {
        highConfidenceCells++;
      }

      const parsed = parseCellValue(cell.value);
      if (parsed.type === 'number') {
        sumScore += parsed.numeric;
        numericCount++;
      } else if (parsed.type === 'absent') {
        absences++;
        totalAbsences++;
        if (absencePenalty && scaleType === 'five_point') {
          // в 5-балльной шкале пропуск не делит средний балл, если не требуется иначе
        }
      } else if (parsed.type === 'excused') {
        excused++;
      } else if (parsed.type === 'pass') {
        sumScore += 1;
        numericCount++;
      }
    }

    let finalScore = 0;
    let completionPct = 0;
    if (scaleType === 'five_point') {
      finalScore = numericCount > 0 ? Number((sumScore / numericCount).toFixed(2)) : 0;
      completionPct = Number(Math.min(100, (finalScore / 5) * 100).toFixed(1));
    } else {
      // МРС (сумма баллов за модуль, ограниченная maxScore)
      finalScore = Number(Math.min(maxScore, sumScore).toFixed(1));
      completionPct = maxScore > 0 ? Number(Math.min(100, (finalScore / maxScore) * 100).toFixed(1)) : 0;
    }

    const highAbsences = absences >= 2;
    const lowScore = numericCount > 0 && completionPct < riskThresholdPct;
    const isRisk = lowScore || highAbsences || (numericCount === 0 && absences > 0);

    let riskReason = '';
    let recommendation = '';
    if (isRisk) {
      const reasons = [];
      if (lowScore) reasons.push(`текущий результат ${finalScore} (${completionPct}% < порога ${riskThresholdPct}%)`);
      if (highAbsences) reasons.push(`${absences} пропусков без уваж. причины`);
      if (numericCount === 0 && absences > 0) reasons.push('нет аттестационных баллов');
      riskReason = reasons.join('; ');
      recommendation = highAbsences
        ? 'Назначить отработку пропущенных занятий и отправить уведомление через куратора группы'
        : 'Предложить доп. задание по текущему модулю до закрытия рубежного контроля';
    }

    const stSummary = {
      eiosOrder: row.eiosOrder,
      studentId: row.studentId,
      fullName: row.fullName,
      finalScore,
      maxScore,
      completionPct,
      absences,
      excused,
      flaggedCells: rowFlagged,
      matchStatus: row.matchStatus,
      isRisk,
      riskReason,
      recommendation
    };

    row.computed = stSummary;
    studentStats.push(stSummary);
    if (isRisk) {
      riskStudents.push(stSummary);
    }
  }

  const avgScore = studentStats.length
    ? Number((studentStats.reduce((acc, s) => acc + s.finalScore, 0) / studentStats.length).toFixed(2))
    : 0;

  const avgPct = studentStats.length
    ? Number((studentStats.reduce((acc, s) => acc + s.completionPct, 0) / studentStats.length).toFixed(1))
    : 0;

  const autoConfirmedPct = totalCells > 0
    ? Number(((highConfidenceCells / totalCells) * 100).toFixed(1))
    : 100;

  return {
    totalStudents: rows.length,
    totalCells,
    flaggedCells,
    editedCells,
    autoConfirmedPct,
    avgScore,
    avgPct,
    maxScore,
    scaleType,
    riskThresholdPct,
    totalAbsences,
    riskCount: riskStudents.length,
    riskStudents,
    droppedCount: (scanData.droppedRows || []).length,
    reorderedCount: rows.filter((r) => r.matchStatus === 'reordered').length,
    newInEiosCount: rows.filter((r) => r.matchStatus === 'new_in_eios').length
  };
}

module.exports = {
  parseCellValue,
  computeAnalytics
};
