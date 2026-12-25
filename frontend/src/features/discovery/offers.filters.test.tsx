import { act, cleanup, screen, waitFor, within } from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'
import { reply } from '../../test/fakeApi'
import { offerCalls, offerPage, offersApi, offersUrl, publishedOffer, visitOffers } from '../../test/offersHarness'

afterEach(() => { cleanup(); vi.unstubAllGlobals() })

async function openFilters(path?: string) {
  const api = offersApi((url) => url === offersUrl
    ? reply(200, offerPage({ items: [publishedOffer('A'), { ...publishedOffer('B'), category: 'Casa' }] })) : undefined)
  const { user } = visitOffers(path)
  await screen.findByRole('list', { name: 'Ofertas' })
  await user.click(screen.getByRole('button', { name: 'Filtros' }))
  await screen.findByRole('heading', { level: 1, name: 'Filtros de ofertas' })
  return { api, user }
}

it('aplica categoria, faixa e ordem, e devolve o foco ao botão Filtros (AC02, AC05)', async () => {
  const { api, user } = await openFilters()
  expect(screen.getByRole('heading', { level: 1 })).toHaveFocus()
  const category = screen.getByRole('combobox', { name: 'Categoria' })
  expect(within(category).getAllByRole('option').map((option) => option.textContent)).toEqual(['Todas as categorias', 'Áudio', 'Casa'])
  await user.selectOptions(category, 'Áudio')
  await user.type(screen.getByRole('textbox', { name: 'Preço mínimo' }), '80')
  await user.type(screen.getByRole('textbox', { name: 'Preço máximo' }), 'R$ 1.899,90')
  await user.selectOptions(screen.getByRole('combobox', { name: 'Ordenação' }), 'Maiores quedas observadas')
  await user.click(screen.getByRole('button', { name: 'Aplicar filtros' }))
  const search = '?category=%C3%81udio&min_price=80.00&max_price=1899.90&sort=opportunity'
  await waitFor(() => expect(offerCalls(api)).toEqual([offersUrl, offersUrl + search]))
  expect(window.location.search).toBe(search)
  await waitFor(() => expect(screen.getByRole('button', { name: 'Filtros' })).toHaveFocus())
  const applied = within(screen.getByRole('list', { name: 'Filtros aplicados' })).getAllByRole('listitem').map((item) => item.textContent)
  expect(applied).toEqual(['Áudio', expect.stringMatching(/^R\$\s80,00 a R\$\s1\.899,90$/), 'Maiores quedas observadas'])
})

it('mostra o erro no campo e não consulta (AC02)', async () => {
  const { api, user } = await openFilters()
  const min = screen.getByRole('textbox', { name: 'Preço mínimo' })
  const max = screen.getByRole('textbox', { name: 'Preço máximo' })
  await user.type(max, 'caro{Enter}')
  expect(max).toBeInvalid()
  expect(max).toHaveAccessibleDescription(/Informe um valor em reais/)
  expect(max).toHaveFocus()
  await user.clear(max)
  await user.type(max, '80')
  await user.type(min, '80,01{Enter}')
  expect(min).toBeInvalid()
  expect(min).toHaveAccessibleDescription('O preço mínimo não pode superar o máximo.')
  expect(min).toHaveFocus()
  expect(max).toBeValid()
  expect(offerCalls(api)).toEqual([offersUrl])
  await user.clear(min)
  await user.type(min, '80{Enter}')
  await waitFor(() => expect(window.location.search).toBe('?min_price=80.00&max_price=80.00'))
})

it('voltar sem aplicar mantém a lista e o foco (AC05)', async () => {
  const { api, user } = await openFilters()
  await user.type(screen.getByRole('textbox', { name: 'Preço mínimo' }), '80')
  await user.click(screen.getByRole('button', { name: 'Voltar para ofertas' }))
  expect(await screen.findByRole('list', { name: 'Ofertas' })).toBeInTheDocument()
  await waitFor(() => expect(screen.getByRole('button', { name: 'Filtros' })).toHaveFocus())
  expect(offerCalls(api)).toEqual([offersUrl])
})

it('avançar até os filtros e voltar de novo devolve o foco ao botão (AC05)', async () => {
  await openFilters()
  for (const again of [true, false]) {
    await act(async () => { window.history.back() })
    await waitFor(() => expect(screen.getByRole('button', { name: 'Filtros' })).toHaveFocus())
    if (again) {
      await act(async () => { window.history.forward() })
      await screen.findByRole('heading', { level: 1, name: 'Filtros de ofertas' })
    }
  }
})

it('envia a categoria exatamente como a fonte a escreve', async () => {
  // O HTML junta espaços repetidos no texto da opção; a API compara a categoria por igualdade.
  offersApi((url) => url === offersUrl ? reply(200, offerPage({ items: [{ ...publishedOffer('A'), category: 'Casa  e Jardim' }] })) : undefined)
  const { user } = visitOffers()
  await screen.findByRole('list', { name: 'Ofertas' })
  await user.click(screen.getByRole('button', { name: 'Filtros' }))
  await user.selectOptions(await screen.findByRole('combobox', { name: 'Categoria' }), screen.getByRole('option', { name: /Casa/ }))
  await user.click(screen.getByRole('button', { name: 'Aplicar filtros' }))
  await waitFor(() => expect(window.location.search).toBe('?category=Casa++e+Jardim'))
})

it('abre preenchido, preserva a busca e limpa os filtros', async () => {
  const { user } = await openFilters('/app/ofertas?q=fone&category=Esporte&min_price=80.00&sort=price_desc')
  // A categoria do endereço continua disponível mesmo sem aparecer nas ofertas carregadas.
  expect(screen.getByRole('combobox', { name: 'Categoria' })).toHaveValue('Esporte')
  expect(screen.getByRole('textbox', { name: 'Preço mínimo' })).toHaveDisplayValue(/^R\$\s80,00$/)
  expect(screen.getByRole('combobox', { name: 'Ordenação' })).toHaveValue('price_desc')
  await user.click(screen.getByRole('button', { name: 'Limpar filtros' }))
  await waitFor(() => expect(window.location.search).toBe('?q=fone'))
})
