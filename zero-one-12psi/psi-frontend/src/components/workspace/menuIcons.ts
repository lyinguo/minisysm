import type { Component } from 'vue'
import { useRenderIcon } from '@/components/ReIcon/src/hooks'
import MdiAccountCash from '~icons/mdi/account-cash'
import MdiAccountDetails from '~icons/mdi/account-details'
import MdiAccountGroup from '~icons/mdi/account-group'
import MdiAccountMultiple from '~icons/mdi/account-multiple'
import MdiAccountMultipleOutline from '~icons/mdi/account-multiple-outline'
import MdiAccountTie from '~icons/mdi/account-tie'
import MdiBank from '~icons/mdi/bank'
import MdiBankTransfer from '~icons/mdi/bank-transfer'
import MdiBarcode from '~icons/mdi/barcode'
import MdiBookOpenVariant from '~icons/mdi/book-open-variant'
import MdiCalendarCheck from '~icons/mdi/calendar-check'
import MdiCartArrowDown from '~icons/mdi/cart-arrow-down'
import MdiCartArrowUp from '~icons/mdi/cart-arrow-up'
import MdiCartCheck from '~icons/mdi/cart-check'
import MdiCartRemove from '~icons/mdi/cart-remove'
import MdiCashCheck from '~icons/mdi/cash-check'
import MdiCashMinus from '~icons/mdi/cash-minus'
import MdiCashPlus from '~icons/mdi/cash-plus'
import MdiChartBar from '~icons/mdi/chart-bar'
import MdiChartLine from '~icons/mdi/chart-line'
import MdiChartTimeline from '~icons/mdi/chart-timeline'
import MdiCheckCircle from '~icons/mdi/check-circle'
import MdiCheckDecagram from '~icons/mdi/check-decagram'
import MdiClipboardList from '~icons/mdi/clipboard-list'
import MdiClipboardListOutline from '~icons/mdi/clipboard-list-outline'
import MdiCog from '~icons/mdi/cog'
import MdiCurrencyUsd from '~icons/mdi/currency-usd'
import MdiDatabase from '~icons/mdi/database'
import MdiDatabaseExport from '~icons/mdi/database-export'
import MdiFileChart from '~icons/mdi/file-chart'
import MdiFileDocument from '~icons/mdi/file-document'
import MdiFileImport from '~icons/mdi/file-import'
import MdiFileTable from '~icons/mdi/file-table'
import MdiFormatListBulletedType from '~icons/mdi/format-list-bulleted-type'
import MdiHistory from '~icons/mdi/history'
import MdiMenu from '~icons/mdi/menu'
import MdiNumeric from '~icons/mdi/numeric'
import MdiPackage from '~icons/mdi/package'
import MdiPackageDown from '~icons/mdi/package-down'
import MdiPackageUp from '~icons/mdi/package-up'
import MdiPackageVariant from '~icons/mdi/package-variant'
import MdiPackageVariantClosed from '~icons/mdi/package-variant-closed'
import MdiPaperclip from '~icons/mdi/paperclip'
import MdiReceipt from '~icons/mdi/receipt'
import MdiSitemap from '~icons/mdi/sitemap'
import MdiStar from '~icons/mdi/star'
import MdiTagMultiple from '~icons/mdi/tag-multiple'
import MdiTruck from '~icons/mdi/truck'
import MdiTruckDelivery from '~icons/mdi/truck-delivery'
import MdiViewDashboard from '~icons/mdi/view-dashboard'
import MdiWarehouse from '~icons/mdi/warehouse'

// Bundle only the route icons used by this workspace, without downloading a full collection.
const routeIcons = new Map<string, Component>(Object.entries({
  'mdi:account-cash': MdiAccountCash,
  'mdi:account-details': MdiAccountDetails,
  'mdi:account-group': MdiAccountGroup,
  'mdi:account-multiple': MdiAccountMultiple,
  'mdi:account-multiple-outline': MdiAccountMultipleOutline,
  'mdi:account-tie': MdiAccountTie,
  'mdi:bank': MdiBank,
  'mdi:bank-transfer': MdiBankTransfer,
  'mdi:barcode': MdiBarcode,
  'mdi:book-open-variant': MdiBookOpenVariant,
  'mdi:calendar-check': MdiCalendarCheck,
  'mdi:cart-arrow-down': MdiCartArrowDown,
  'mdi:cart-arrow-up': MdiCartArrowUp,
  'mdi:cart-check': MdiCartCheck,
  'mdi:cart-remove': MdiCartRemove,
  'mdi:cash-check': MdiCashCheck,
  'mdi:cash-minus': MdiCashMinus,
  'mdi:cash-plus': MdiCashPlus,
  'mdi:chart-bar': MdiChartBar,
  'mdi:chart-line': MdiChartLine,
  'mdi:chart-timeline': MdiChartTimeline,
  'mdi:check-circle': MdiCheckCircle,
  'mdi:check-decagram': MdiCheckDecagram,
  'mdi:clipboard-list': MdiClipboardList,
  'mdi:clipboard-list-outline': MdiClipboardListOutline,
  'mdi:cog': MdiCog,
  'mdi:currency-usd': MdiCurrencyUsd,
  'mdi:database': MdiDatabase,
  'mdi:database-export': MdiDatabaseExport,
  'mdi:file-chart': MdiFileChart,
  'mdi:file-document': MdiFileDocument,
  'mdi:file-import': MdiFileImport,
  'mdi:file-table': MdiFileTable,
  'mdi:format-list-bulleted-type': MdiFormatListBulletedType,
  'mdi:history': MdiHistory,
  'mdi:menu': MdiMenu,
  'mdi:numeric': MdiNumeric,
  'mdi:package': MdiPackage,
  'mdi:package-down': MdiPackageDown,
  'mdi:package-up': MdiPackageUp,
  'mdi:package-variant': MdiPackageVariant,
  'mdi:package-variant-closed': MdiPackageVariantClosed,
  'mdi:paperclip': MdiPaperclip,
  'mdi:receipt': MdiReceipt,
  'mdi:sitemap': MdiSitemap,
  'mdi:star': MdiStar,
  'mdi:tag-multiple': MdiTagMultiple,
  'mdi:truck': MdiTruck,
  'mdi:truck-delivery': MdiTruckDelivery,
  'mdi:view-dashboard': MdiViewDashboard,
  'mdi:warehouse': MdiWarehouse,
}))

export function menuIcon(name?: string) {
  const key = name || 'mdi:menu'
  return routeIcons.get(key) || useRenderIcon(key)
}
