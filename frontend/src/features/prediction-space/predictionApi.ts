import { getPrediction, type PredictionResult, type PredictionOptions } from '../../api/client'

export async function fetchPrediction(
  ticker: string,
  opts?: PredictionOptions,
): Promise<PredictionResult> {
  const mergedOpts: PredictionOptions = {
    timeHorizon: 'medium_term',
    includeRaw: true,
    ...opts,
  }

  try {
    return await getPrediction(ticker, mergedOpts)
  } catch (error) {
    const clean = ticker.trim().toUpperCase()
    return {
      data_status: 'unavailable',
      data_limitation: error instanceof Error ? error.message : 'Prediction backend unavailable.',
      prediction_id: `unavailable-${clean}-${Date.now()}`,
      target: `${clean} Market Outlook`,
      ticker: clean,
      entity_id: null,
      prediction: 'Provider-backed prediction is unavailable. No directional conclusion was generated.',
      direction: 'UNCERTAIN',
      confidence: 0,
      time_horizon: mergedOpts.timeHorizon ?? 'medium_term',
      supporting_factors: [],
      contradictory_factors: [],
      risk_factors: [],
      alternative_scenarios: [],
      assumptions: [],
      uncertainties: ['Prediction service unavailable.'],
      reasoning_summary: 'No forecast is shown because the prediction backend did not return an evidence-backed result.',
      evidence: [],
      agent_contributions: {},
      historical_output: null,
      geopolitical_output: null,
      created_at: new Date().toISOString(),
    }
  }
}
