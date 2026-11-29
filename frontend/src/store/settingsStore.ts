import { create } from 'zustand'

export interface Preferences {
  sources: {
    huggingface: boolean
    arxiv: boolean
    pubmed: boolean
    openalex: boolean
    biorxiv: boolean
    medrxiv: boolean
    core: boolean
  }
  notifications: {
    newPapers: boolean
    contradictions: boolean
    bottlenecks: boolean
    hypotheses: boolean
    dailyDigest: boolean
  }
  processing: {
    autoIndex: boolean
    replayOnNewData: boolean
    crossDomainAnalysis: boolean
    parallelFetch: boolean
  }
  cacheTtlSeconds: number
  defaultPaperLimit: number
  discoveryDomain: string
  localOnly: boolean
  retentionDays: number
}

export const DEFAULT_PREFERENCES: Preferences = {
  sources: {
    arxiv: true,
    huggingface: true,
    pubmed: true,
    openalex: true,
    biorxiv: true,
    medrxiv: true,
    core: false,
  },
  notifications: {
    newPapers: true,
    contradictions: true,
    bottlenecks: true,
    hypotheses: true,
    dailyDigest: true,
  },
  processing: {
    autoIndex: true,
    replayOnNewData: true,
    crossDomainAnalysis: true,
    parallelFetch: true,
  },
  cacheTtlSeconds: 300,
  defaultPaperLimit: 25,
  discoveryDomain: '',
  localOnly: false,
  retentionDays: 90,
}

function loadInitialPrefs(): Preferences {
  try {
    const raw = localStorage.getItem('gsm_settings')
    if (raw) {
      const parsed = JSON.parse(raw)
      return {
        ...DEFAULT_PREFERENCES,
        ...parsed,
        sources: { ...DEFAULT_PREFERENCES.sources, ...(parsed.sources || {}) },
        notifications: { ...DEFAULT_PREFERENCES.notifications, ...(parsed.notifications || {}) },
        processing: { ...DEFAULT_PREFERENCES.processing, ...(parsed.processing || {}) },
      }
    }
  } catch {}
  return DEFAULT_PREFERENCES
}

interface SettingsStore {
  prefs: Preferences
  setPrefs: (newPrefs: Preferences) => void
  updateGroup: (group: 'sources' | 'notifications' | 'processing', key: string, value: boolean) => void
  updateField: <K extends keyof Preferences>(field: K, value: Preferences[K]) => void
  saveToStorage: () => void
}

export const useSettingsStore = create<SettingsStore>((set, get) => ({
  prefs: loadInitialPrefs(),

  setPrefs: (newPrefs: Preferences) => {
    localStorage.setItem('gsm_settings', JSON.stringify(newPrefs))
    set({ prefs: newPrefs })
  },

  updateGroup: (group, key, value) => {
    const current = get().prefs
    const updated = {
      ...current,
      [group]: {
        ...current[group],
        [key]: value,
      },
    }
    localStorage.setItem('gsm_settings', JSON.stringify(updated))
    set({ prefs: updated })
  },

  updateField: (field, value) => {
    const current = get().prefs
    const updated = {
      ...current,
      [field]: value,
    }
    localStorage.setItem('gsm_settings', JSON.stringify(updated))
    set({ prefs: updated })
  },

  saveToStorage: () => {
    localStorage.setItem('gsm_settings', JSON.stringify(get().prefs))
  },
}))
