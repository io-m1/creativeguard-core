/// <reference types="cypress" />

describe('Authentication Flow', () => {
  beforeEach(() => {
    cy.visit('http://localhost:3000/login');
  });

  it('should display login page with email and password fields', () => {
    cy.get('input[type="email"]').should('be.visible');
    cy.get('input[type="password"]').should('be.visible');
    cy.contains('button', 'Sign in').should('be.visible');
  });

  it('should show error for invalid credentials', () => {
    cy.get('input[type="email"]').type('test@example.com');
    cy.get('input[type="password"]').type('wrongpassword');
    cy.contains('button', 'Sign in').click();

    // Should show error message (adjust selector based on actual implementation)
    cy.contains('Invalid email or password').should('be.visible', { timeout: 5000 });
  });

  it('should successfully login with valid credentials', () => {
    // This test requires a test user to exist in the backend
    // In production, use a test database or fixture
    cy.get('input[type="email"]').type('test@creativeguard.app');
    cy.get('input[type="password"]').type('TestPassword123');
    cy.contains('button', 'Sign in').click();

    // Should redirect to dashboard
    cy.url().should('include', '/dashboard', { timeout: 5000 });
    cy.contains('h1', /Dashboard|Claims/).should('be.visible');
  });

  it('should navigate to register page', () => {
    cy.contains('a', /register|sign up/i).click();
    cy.url().should('include', '/register');
    cy.contains('h1', 'Create account').should('be.visible');
  });
});

describe('Registration Flow', () => {
  beforeEach(() => {
    cy.visit('http://localhost:3000/register');
  });

  it('should display registration form', () => {
    cy.get('input[type="text"]').first().should('be.visible'); // name field
    cy.get('input[type="email"]').should('be.visible');
    cy.get('input[type="password"]').should('have.length', 2); // password + confirm
    cy.contains('button', 'Create').should('be.visible');
  });

  it('should show error for mismatched passwords', () => {
    cy.get('input[type="text"]').first().type('John Doe');
    cy.get('input[type="email"]').type('john@example.com');
    cy.get('input[type="password"]').first().type('Password123');
    cy.get('input[type="password"]').last().type('Password456');
    cy.contains('button', 'Create').click();

    cy.contains('Passwords do not match').should('be.visible');
  });

  it('should show error for short password', () => {
    cy.get('input[type="text"]').first().type('John Doe');
    cy.get('input[type="email"]').type('john@example.com');
    cy.get('input[type="password"]').first().type('short');
    cy.get('input[type="password"]').last().type('short');
    cy.contains('button', 'Create').click();

    cy.contains('Password must be at least 8 characters').should('be.visible');
  });

  it('should navigate back to login', () => {
    cy.contains('a', /sign in|login/i).click();
    cy.url().should('include', '/login');
    cy.contains('h1', 'Welcome back').should('be.visible');
  });
});
