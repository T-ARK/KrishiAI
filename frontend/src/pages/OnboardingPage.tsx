import React, { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { AlertCircle, Sprout } from 'lucide-react'
import { Button, Card, Input, Select } from '@/components/ui/primitives'
import { api } from '@/lib/api'
import { useAuth } from '@/lib/auth'
import {
  SUPPORTED_LANGUAGE_OPTIONS,
  hasExplicitLanguageSelection,
  useI18n,
  type LanguageCode,
} from '@/lib/i18n'
import { useIndianLocations } from '@/lib/locations'
import { IRRIGATION_TYPES, SOIL_TYPES } from '@/lib/utils'

export function OnboardingPage() {
  const { user, refreshUser } = useAuth()
  const { t, language, setLanguage } = useI18n()
  const states = useIndianLocations()
  const navigate = useNavigate()

  const [farmerName, setFarmerName] = useState(user?.name || '')
  const [stateVal, setStateVal] = useState(user?.state || 'Kerala')
  const [districtVal, setDistrictVal] = useState(user?.district || 'Wayanad')
  const [village, setVillage] = useState('')
  const [prefLang, setPrefLang] = useState<LanguageCode>(language || user?.preferred_language || 'en')
  const [farmSize, setFarmSize] = useState('2.5')
  const [soilType, setSoilType] = useState('Laterite')
  const [mainCrops, setMainCrops] = useState('Black Pepper, Coconut')
  const [irrigationType, setIrrigationType] = useState('Rainfed')
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    setPrefLang(language)
  }, [language])

  useEffect(() => {
    api
      .get<any>('/api/farmer/profile')
      .then((p) => {
        setFarmerName(p.farmer_name)
        setStateVal(p.state)
        setDistrictVal(p.district)
        setVillage(p.village || '')
        if (!hasExplicitLanguageSelection() && p.preferred_language) {
          setPrefLang(p.preferred_language)
        }
        setFarmSize(String(p.farm_size_acres))
        setSoilType(p.soil_type)
        setMainCrops((p.main_crops || []).join(', '))
        setIrrigationType(p.irrigation_type)
      })
      .catch(() => {
        // Not yet onboarded
      })
  }, [])

  const handleStateChange = (newState: string) => {
    setStateVal(newState)
    const dists = states[newState] || []
    setDistrictVal(dists[0] || '')
  }

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError(null)
    setSaving(true)

    try {
      const cropsList = mainCrops
        .split(',')
        .map((c) => c.trim())
        .filter(Boolean)
      if (!cropsList.length) {
        setError('Please enter at least one primary crop.')
        setSaving(false)
        return
      }
      await api.put('/api/farmer/profile', {
        farmer_name: farmerName,
        state: stateVal,
        district: districtVal,
        village: village || null,
        preferred_language: prefLang,
        farm_size_acres: Number(farmSize),
        soil_type: soilType,
        main_crops: cropsList,
        irrigation_type: irrigationType,
      })
      setLanguage(prefLang, { explicit: true })
      await refreshUser()
      navigate('/dashboard')
    } catch (err: any) {
      setError(err?.message || 'Could not save farmer profile.')
    } finally {
      setSaving(false)
    }
  }

  return (
    <div className="mx-auto max-w-3xl py-6">
      <Card className="p-6 sm:p-8">
        <div className="mb-6 flex items-center gap-3">
          <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-emerald-50 text-[#166534] dark:bg-emerald-950/60 dark:text-[#84CC16]">
            <Sprout className="h-6 w-6" />
          </div>
          <div>
            <h1 className="font-display text-2xl font-bold text-slate-900 dark:text-white">
              {t('onboarding.title')}
            </h1>
            <p className="text-sm text-slate-500 dark:text-slate-400">{t('onboarding.subtitle')}</p>
          </div>
        </div>

        {error && (
          <div className="mb-4 flex items-center gap-2 rounded-xl border border-red-200 bg-red-50 p-3 text-xs font-medium text-red-700">
            <AlertCircle className="h-4 w-4" />
            <span>{error}</span>
          </div>
        )}

        <form onSubmit={handleSubmit} className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <div>
            <label className="mb-1.5 block text-xs font-semibold text-slate-700 dark:text-slate-300">
              {t('onboarding.farmerName')}
            </label>
            <Input required value={farmerName} onChange={(e) => setFarmerName(e.target.value)} />
          </div>

          <div>
            <label className="mb-1.5 block text-xs font-semibold text-slate-700 dark:text-slate-300">
              {t('onboarding.language')}
            </label>
            <Select
              value={prefLang}
              onChange={(e) => {
                const next = e.target.value as LanguageCode
                setPrefLang(next)
                setLanguage(next, { explicit: true })
              }}
            >
              {SUPPORTED_LANGUAGE_OPTIONS.map((opt) => (
                <option key={opt.code} value={opt.code}>
                  {opt.nativeName} ({opt.name})
                </option>
              ))}
            </Select>
          </div>

          <div>
            <label className="mb-1.5 block text-xs font-semibold text-slate-700 dark:text-slate-300">
              {t('onboarding.state')}
            </label>
            <Select value={stateVal} onChange={(e) => handleStateChange(e.target.value)}>
              {Object.keys(states).map((st) => (
                <option key={st} value={st}>
                  {st}
                </option>
              ))}
            </Select>
          </div>

          <div>
            <label className="mb-1.5 block text-xs font-semibold text-slate-700 dark:text-slate-300">
              {t('onboarding.district')}
            </label>
            <Input
              list="onboarding-districts"
              required
              value={districtVal}
              onChange={(e) => setDistrictVal(e.target.value)}
              placeholder={t('onboarding.district')}
            />
            <datalist id="onboarding-districts">
              {(states[stateVal] || []).map((d) => (
                <option key={d} value={d} />
              ))}
            </datalist>
          </div>

          <div>
            <label className="mb-1.5 block text-xs font-semibold text-slate-700 dark:text-slate-300">
              {t('onboarding.village')}
            </label>
            <Input
              value={village}
              onChange={(e) => setVillage(e.target.value)}
              placeholder="e.g., Kalpetta"
            />
          </div>

          <div>
            <label className="mb-1.5 block text-xs font-semibold text-slate-700 dark:text-slate-300">
              {t('onboarding.farmSize')}
            </label>
            <Input
              type="number"
              step="0.1"
              min="0.1"
              required
              value={farmSize}
              onChange={(e) => setFarmSize(e.target.value)}
            />
          </div>

          <div>
            <label className="mb-1.5 block text-xs font-semibold text-slate-700 dark:text-slate-300">
              {t('onboarding.soilType')}
            </label>
            <Select value={soilType} onChange={(e) => setSoilType(e.target.value)}>
              {SOIL_TYPES.map((s) => (
                <option key={s} value={s}>
                  {s}
                </option>
              ))}
            </Select>
          </div>

          <div>
            <label className="mb-1.5 block text-xs font-semibold text-slate-700 dark:text-slate-300">
              {t('onboarding.irrigationType')}
            </label>
            <Select value={irrigationType} onChange={(e) => setIrrigationType(e.target.value)}>
              {IRRIGATION_TYPES.map((ir) => (
                <option key={ir} value={ir}>
                  {ir}
                </option>
              ))}
            </Select>
          </div>

          <div className="sm:col-span-2">
            <label className="mb-1.5 block text-xs font-semibold text-slate-700 dark:text-slate-300">
              {t('onboarding.mainCrops')}
            </label>
            <Input
              required
              value={mainCrops}
              onChange={(e) => setMainCrops(e.target.value)}
              placeholder="Black Pepper, Rice, Banana"
            />
          </div>

          <div className="pt-2 sm:col-span-2">
            <Button type="submit" size="lg" className="w-full" disabled={saving}>
              {saving ? t('common.saving') : t('onboarding.saveAndContinue')}
            </Button>
          </div>
        </form>
      </Card>
    </div>
  )
}
