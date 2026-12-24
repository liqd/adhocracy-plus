import { Modal } from 'bootstrap'

const CONTAINER_ID = 'notifications-container'
const LIVE_REGION_ID = 'notifications-live-region'
const DELETE_ALL_MODAL_ID = 'delete-all-notifications-modal'
const DELETE_ALL_FORM_ID = 'delete-all-notifications-form'
const ALERT_DISMISS_MS = 8000

function removeAlert (alert) {
  const list = alert.closest('ul')
  alert.remove()

  if (list && list.children.length === 0) {
    const cardBody = list.closest('.card-body')
    const emptyState = cardBody && cardBody.querySelector('.notification-empty')
    if (emptyState) {
      emptyState.classList.remove('d-none')
    }
  }
}

function initAlert (alert) {
  if (!alert || alert.dataset.alertInitialized === 'true') {
    return
  }
  alert.dataset.alertInitialized = 'true'

  const closeButton = alert.querySelector('[data-alert-close]')
  if (closeButton) {
    closeButton.addEventListener('click', () => removeAlert(alert))
  }

  if (!alert.hasAttribute('data-autodismiss')) {
    return
  }

  let timer = null
  const startTimer = () => {
    window.clearTimeout(timer)
    timer = window.setTimeout(() => {
      removeAlert(alert)
    }, ALERT_DISMISS_MS)
  }
  const stopTimer = () => {
    window.clearTimeout(timer)
  }

  alert.addEventListener('mouseenter', stopTimer)
  alert.addEventListener('mouseleave', startTimer)
  alert.addEventListener('focusin', stopTimer)
  alert.addEventListener('focusout', startTimer)
  startTimer()
}

function initAlerts () {
  document.querySelectorAll('.alert').forEach(initAlert)
}

function announce (message) {
  const region = document.getElementById(LIVE_REGION_ID)
  if (!region || !message) {
    return
  }
  region.textContent = ''
  window.requestAnimationFrame(() => {
    region.textContent = message
  })
}

function announceHtmxError () {
  const container = document.getElementById(CONTAINER_ID)
  if (!container) {
    return
  }
  announce(container.dataset.errorMessage)
}

function populateDeleteAllModal (event) {
  const trigger = event.relatedTarget
  const modal = event.target
  if (!trigger || !modal || modal.id !== DELETE_ALL_MODAL_ID) {
    return
  }

  const filter = modal.querySelector('[data-delete-all-filter]')
  const page = modal.querySelector('[data-delete-all-page]')
  const description = modal.querySelector('[data-delete-all-description]')

  if (filter) {
    filter.value = trigger.dataset.filter || ''
  }
  if (page) {
    page.value = trigger.dataset.page || '1'
  }
  if (description) {
    description.textContent = trigger.dataset.confirmMessage || ''
  }
}

function focusElement (element) {
  if (!element) {
    return false
  }
  if (!element.hasAttribute('tabindex')) {
    element.setAttribute('tabindex', '-1')
  }
  element.focus({ preventScroll: true })
  return true
}

function focusLatestAlert () {
  return focusElement(
    document.querySelector(`#${CONTAINER_ID} .notification-inline-alert`)
  )
}

function focusSwappedTarget () {
  if (focusLatestAlert()) {
    return true
  }
  const restored = document.querySelector('[data-focus-after-swap]')
  if (restored) {
    restored.removeAttribute('data-focus-after-swap')
    return focusElement(restored)
  }
  return false
}

function focusAfterSwap () {
  if (document.activeElement && document.activeElement !== document.body) {
    return
  }
  focusSwappedTarget()
}

document.addEventListener('DOMContentLoaded', initAlerts)
document.addEventListener('show.bs.modal', populateDeleteAllModal)

document.addEventListener('hidden.bs.modal', (event) => {
  if (!event.target || event.target.id !== DELETE_ALL_MODAL_ID) {
    return
  }

  window.setTimeout(() => {
    if (document.activeElement === document.body) {
      focusLatestAlert()
    }
  }, 0)
})

document.addEventListener('htmx:beforeRequest', (event) => {
  const element = event.detail.elt
  if (!element || element.id !== DELETE_ALL_FORM_ID) {
    return
  }

  const modalElement = document.getElementById(DELETE_ALL_MODAL_ID)
  if (modalElement) {
    Modal.getOrCreateInstance(modalElement).hide()
  }
})

document.addEventListener('htmx:afterSettle', () => {
  initAlerts()
  focusAfterSwap()
})

document.addEventListener('htmx:responseError', announceHtmxError)
document.addEventListener('htmx:sendError', announceHtmxError)
