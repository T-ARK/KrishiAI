import { clsx, type ClassValue } from 'clsx'
import { twMerge } from 'tailwind-merge'
import indianStatesData from '@locales/indian_states_districts.json'

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs))
}

export const SOIL_TYPES = [
  'Alluvial',
  'Black',
  'Red',
  'Laterite',
  'Loamy',
  'Sandy Loam',
  'Clay Loam',
  'Coastal Sandy',
  'Forest Loam',
]

export const IRRIGATION_TYPES = [
  'Rainfed',
  'Drip',
  'Sprinkler',
  'Canal',
  'Borewell',
  'Moderate',
  'Mixed',
]

export const COMMON_CROPS = [
  'Rice (Paddy)',
  'Wheat',
  'Maize',
  'Bajra (Pearl Millet)',
  'Jowar (Sorghum)',
  'Finger Millet (Ragi)',
  'Barley',
  'Chickpea (Bengal Gram)',
  'Pigeonpea (Arhar / Tur)',
  'Moong (Green Gram)',
  'Urad (Black Gram)',
  'Groundnut',
  'Soybean',
  'Mustard',
  'Cotton',
  'Sugarcane',
  'Jute',
  'Black Pepper',
  'Coconut',
  'Cardamom',
  'Turmeric',
  'Ginger',
  'Banana',
  'Tomato',
  'Potato',
  'Onion',
]

export const GROWING_SEASONS = ['Kharif', 'Rabi', 'Zaid', 'Perennial', 'Whole Year'] as const

export const INDIAN_STATES: Record<string, string[]> = indianStatesData

export function getCurrentIndianSeason(): 'Kharif' | 'Rabi' | 'Zaid' {
  const m = new Date().getMonth() + 1
  if (m >= 6 && m <= 10) return 'Kharif'
  if (m >= 11 || m <= 3) return 'Rabi'
  return 'Zaid'
}

export function getGreetingKey(): 'goodMorning' | 'goodAfternoon' | 'goodEvening' {
  const hr = new Date().getHours()
  if (hr < 12) return 'goodMorning'
  if (hr < 17) return 'goodAfternoon'
  return 'goodEvening'
}
