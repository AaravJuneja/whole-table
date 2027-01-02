// SPDX-License-Identifier: AGPL-3.0-only
// Additional term: see NOTICE
// UEFA's five-season country ranking at the end of each season, or at `asOf` while one is being played.
// Sources: UEFA and, for the older archives, Bert Kassies's end-of-season tables.
// The model never sees these.
interface Ranking { asOf?: string; archive?: string; places: Record<string, [position: number, points: number]> }
export const uefa: Record<string, Ranking> = {
  '2016/17': {archive: 'https://kassiesa.net/uefa/data/method4/crank2017.html', places: {'la-liga': [1, 104.998], 'bundesliga': [2, 79.498], 'premier-league': [3, 75.962], 'serie-a': [4, 73.332],
    'ligue-1': [5, 56.665], 'primeira-liga': [7, 49.332], 'eredivisie': [13, 31.063]}},
  '2017/18': {archive: 'https://kassiesa.net/uefa/data/method5/crank2018.html', places: {'la-liga': [1, 106.998], 'premier-league': [2, 79.605], 'serie-a': [3, 76.249], 'bundesliga': [4, 71.427],
    'ligue-1': [5, 56.415], 'primeira-liga': [7, 47.248], 'eredivisie': [14, 29.749]}},
  '2018/19': {archive: 'https://kassiesa.net/uefa/data/method5/crank2019.html', places: {'la-liga': [1, 103.569], 'premier-league': [2, 85.462], 'serie-a': [3, 74.725], 'bundesliga': [4, 71.927],
    'ligue-1': [5, 58.498], 'primeira-liga': [7, 48.232], 'eredivisie': [11, 32.433]}},
  '2019/20': {archive: 'https://kassiesa.net/uefa/data/method5/crank2020.html', places: {'la-liga': [1, 102.283], 'premier-league': [2, 90.462], 'bundesliga': [3, 74.784], 'serie-a': [4, 70.653],
    'ligue-1': [5, 59.248], 'primeira-liga': [6, 49.449], 'eredivisie': [10, 35.750]}},
  '2020/21': {archive: 'https://kassiesa.net/uefa/data/method5/crank2021.html', places: {'premier-league': [1, 100.569], 'la-liga': [2, 97.855], 'serie-a': [3, 75.438], 'bundesliga': [4, 73.570],
    'ligue-1': [5, 56.081], 'primeira-liga': [6, 48.549], 'eredivisie': [7, 39.200]}},
  '2021/22': {archive: 'https://kassiesa.net/uefa/data/method5/crank2022.html', places: {'premier-league': [1, 106.641], 'la-liga': [2, 96.141], 'serie-a': [3, 76.902], 'bundesliga': [4, 75.213],
    'ligue-1': [5, 60.081], 'primeira-liga': [6, 53.382], 'eredivisie': [7, 49.300]}},
  '2022/23': {archive: 'https://kassiesa.net/uefa/data/method5/crank2023.html', places: {'premier-league': [1, 109.570], 'la-liga': [2, 92.998], 'bundesliga': [3, 82.481], 'serie-a': [4, 81.926],
    'ligue-1': [5, 61.164], 'eredivisie': [6, 59.900], 'primeira-liga': [7, 56.216]}},
  '2023/24': {archive: 'https://kassiesa.net/uefa/data/method5/crank2024.html', places: {'premier-league': [1, 104.303], 'serie-a': [2, 90.284], 'la-liga': [3, 89.489], 'bundesliga': [4, 86.624],
    'ligue-1': [5, 66.831], 'eredivisie': [6, 61.3], 'primeira-liga': [7, 56.316]}},
  '2024/25': {places: {'premier-league': [1, 115.196], 'serie-a': [2, 97.231], 'la-liga': [3, 94.453], 'bundesliga': [4, 86.331],
    'ligue-1': [5, 73.093], 'eredivisie': [6, 67.15], 'primeira-liga': [7, 62.266]}},
  '2025/26': {places: {'premier-league': [1, 119.519], 'serie-a': [2, 99.946], 'la-liga': [3, 97.046], 'bundesliga': [4, 92.902],
    'ligue-1': [5, 83.498], 'primeira-liga': [6, 73.166], 'eredivisie': [7, 67.929]}},
  '2026/27': {asOf: '2026-12-17', places: {'premier-league': [1, 109.935], 'serie-a': [2, 95.732], 'la-liga': [3, 89.649], 'bundesliga': [4, 88.438],
    'ligue-1': [5, 75.796], 'primeira-liga': [6, 71.825], 'eredivisie': [8, 59.187]}},
};
