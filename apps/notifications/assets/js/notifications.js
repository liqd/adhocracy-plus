import { Modal } from 'bootstrap'

const CONTAINER_ID = 'notifications-container'
const ALERT_CONTAINER_ID = 'notifications-alert-container'
const LIVE_REGION_ID = 'notifications-live-region'
const DELETE_ALL_MODAL_ID = 'delete-all-notifications-modal'
const DELETE_ALL_FORM_ID = 'delete-all-notifications-form'
const ALERT_DISMISS_MS = 8000

function initAlert (alert) {
  if (!alert || alert.dataset.alertInitialized === 'true') {
    return
  }
  alert.dataset.alertInitialized = 'true'

  if (!alert.hasAttribute('data-autodismiss')) {
    return
  }

  let timer = null
  const startTimer = () => {
    window.clearTimeout(timer)
    timer = window.setTimeout(() => {
      alert.remove()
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
  document
    .querySelectorAll(`#${ALERT_CONTAINER_ID} .alert`)
    .forEach(initAlert)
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

  const section = modal.querySelector('[data-delete-all-section]')
  const interactionsPage = modal.querySelector(
    '[data-delete-all-interactions-page]'
  )
  const projectsPage = modal.querySelector('[data-delete-all-projects-page]')
  const description = modal.querySelector('[data-delete-all-description]')

  if (section) {
    section.value = trigger.dataset.section || ''
  }
  if (interactionsPage) {
    interactionsPage.value = trigger.dataset.interactionsPage || '1'
  }
  if (projectsPage) {
    projectsPage.value = trigger.dataset.projectsPage || '1'
  }
  if (description) {
    description.textContent = trigger.dataset.confirmMessage || ''
  }
}

function focusLatestAlert () {
  const alert = document.querySelector(
    `#${ALERT_CONTAINER_ID} .alert`
  )
  if (!alert) {
    return false
  }

  if (!alert.hasAttribute('tabindex')) {
    alert.setAttribute('tabindex', '-1')
  }
  alert.focus({ preventScroll: true })
  return true
}

function focusAlertAfterSwap (event) {
  const target = event.detail.target
  if (!target || target.id !== CONTAINER_ID) {
    return
  }

  const activeElement = document.activeElement
  if (activeElement && activeElement !== document.body) {
    return
  }

  focusLatestAlert()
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

document.addEventListener('htmx:afterSettle', (event) => {
  initAlerts()
  focusAlertAfterSwap(event)
})

document.addEventListener('htmx:responseError', announceHtmxError)
document.addEventListener('htmx:sendError', announceHtmxError)
