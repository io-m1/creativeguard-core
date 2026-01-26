/// <reference types="cypress" />

describe('Dashboard', () => {
  beforeEach(() => {
    // Login first
    cy.visit('http://localhost:3000/login');
    cy.get('input[type="email"]').type('test@creativeguard.app');
    cy.get('input[type="password"]').type('TestPassword123');
    cy.contains('button', 'Sign in').click();
    cy.url().should('include', '/dashboard', { timeout: 5000 });
  });

  it('should display dashboard home page', () => {
    cy.contains('h1', /Dashboard|Overview/i).should('be.visible');
  });

  it('should display stats cards', () => {
    // Look for stat cards with numbers
    cy.get('[class*="stat"], [class*="card"]').should('have.length.greaterThan', 2);
  });

  it('should navigate to claims page', () => {
    cy.contains('a', /claims/i).click();
    cy.url().should('include', '/dashboard/claims', { timeout: 5000 });
    cy.contains('h1', 'Claims').should('be.visible', { timeout: 5000 });
  });

  it('should navigate to upload page', () => {
    cy.contains('a', /upload/i).click();
    cy.url().should('include', '/dashboard/upload', { timeout: 5000 });
    cy.contains('h1', 'Upload').should('be.visible', { timeout: 5000 });
  });

  it('should navigate to validations page', () => {
    cy.contains('a', /validations/i).click();
    cy.url().should('include', '/dashboard/validations', { timeout: 5000 });
    cy.contains('h1', 'Validations').should('be.visible', { timeout: 5000 });
  });

  it('should navigate to settings page', () => {
    cy.contains('a', /settings/i).click();
    cy.url().should('include', '/dashboard/settings', { timeout: 5000 });
    cy.contains('h1', 'Settings').should('be.visible', { timeout: 5000 });
  });
});

describe('Claims Upload', () => {
  beforeEach(() => {
    cy.visit('http://localhost:3000/login');
    cy.get('input[type="email"]').type('test@creativeguard.app');
    cy.get('input[type="password"]').type('TestPassword123');
    cy.contains('button', 'Sign in').click();
    cy.url().should('include', '/dashboard', { timeout: 5000 });
    cy.visit('http://localhost:3000/dashboard/upload');
  });

  it('should display upload form', () => {
    cy.contains('h1', 'Upload Claim').should('be.visible');
    cy.contains('label', 'Thumbnail Image').should('be.visible');
    cy.contains('label', 'License Type').should('be.visible');
  });

  it('should allow file selection via browse button', () => {
    // Create a test image file
    cy.get('input[type="file"]').selectFile({
      contents: Cypress.Buffer.from('fake image content'),
      fileName: 'test-image.png',
      mimeType: 'image/png',
    });

    // Should show preview
    cy.get('img[alt="Preview"]').should('be.visible', { timeout: 5000 });
  });

  it('should allow drag and drop', () => {
    const dataTransfer = new DataTransfer();
    const file = new File(['fake image content'], 'test-image.png', {
      type: 'image/png',
    });
    dataTransfer.items.add(file);

    cy.get('[class*="drag"]').trigger('drop', { dataTransfer });
    cy.get('img[alt="Preview"]').should('be.visible', { timeout: 5000 });
  });

  it('should validate license type selection', () => {
    cy.get('select').should('exist');
    cy.get('select').should('have.value', 'single-use');

    cy.get('select').select('series');
    cy.get('select').should('have.value', 'series');

    cy.get('select').select('brand');
    cy.get('select').should('have.value', 'brand');
  });

  it('should disable upload button when no file selected', () => {
    cy.contains('button', /Register|Upload/).should('be.disabled');
  });

  it('should enable upload button when file is selected', () => {
    cy.get('input[type="file"]').selectFile({
      contents: Cypress.Buffer.from('fake image content'),
      fileName: 'test-image.png',
      mimeType: 'image/png',
    });

    cy.contains('button', /Register|Upload/).should('not.be.disabled');
  });
});
