'use client';

import Link from 'next/link';
import { Header } from '@/components/Header';
import { Footer } from '@/components/Footer';
import { Button } from '@/components/Button';
import { Card, CardBody } from '@/components/Card';
import { Logo } from '@/components/Logo';

const features = [
  {
    icon: '🔐',
    title: 'Cryptographic Fingerprinting',
    description: 'Advanced hash-based algorithms create unique digital fingerprints for every piece of content.',
  },
  {
    icon: '⛓️',
    title: 'Blockchain Verification',
    description: 'Immutable proof stored on blockchain ensures your originality claim can never be disputed.',
  },
  {
    icon: '📜',
    title: 'Digital Certificates',
    description: 'Generate shareable, timestamped certificates proving ownership and creation date.',
  },
  {
    icon: '🔍',
    title: 'Plagiarism Detection',
    description: 'Compare content against our database to instantly detect unauthorized copies.',
  },
  {
    icon: '⚡',
    title: 'Real-time Alerts',
    description: 'Get notified immediately when your content is detected elsewhere online.',
  },
  {
    icon: '📱',
    title: 'Easy Integration',
    description: 'Simple API and SDK for seamless integration into your existing workflows.',
  },
];

const pricingPlans = [
  {
    name: 'Creator',
    price: '$9',
    period: '/month',
    description: 'Perfect for individual creators',
    features: [
      'Up to 50 content fingerprints',
      'Basic plagiarism detection',
      'Digital certificates',
      'Email support',
    ],
    cta: 'Get Started',
    highlighted: false,
  },
  {
    name: 'Professional',
    price: '$49',
    period: '/month',
    description: 'For active creators and small teams',
    features: [
      'Unlimited fingerprints',
      'Advanced plagiarism detection',
      'Custom branding',
      'API access',
      'Priority support',
      'Usage analytics',
    ],
    cta: 'Start Free Trial',
    highlighted: true,
  },
  {
    name: 'Enterprise',
    price: 'Custom',
    period: 'pricing',
    description: 'For organizations and agencies',
    features: [
      'Everything in Professional',
      'Dedicated account manager',
      'Custom integrations',
      'White-label solution',
      'SLA guarantee',
      'Advanced analytics',
    ],
    cta: 'Contact Sales',
    highlighted: false,
  },
];

const navItems = [
  { label: 'Features', href: '#features' },
  { label: 'Pricing', href: '#pricing' },
  { label: 'How it Works', href: '#how' },
];

export default function Home() {
  return (
    <div className="min-h-screen flex flex-col">
      <Header navItems={navItems} />

      <main className="flex-1">
        {/* Hero Section */}
        <section className="bg-gradient-to-br from-brand-50 via-white to-accent-50 py-20 sm:py-32">
          <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
            <div className="grid md:grid-cols-2 gap-12 items-center">
              <div>
                <div className="flex items-center gap-2 mb-4">
                  <Logo variant="icon" size="lg" />
                </div>
                <h1 className="text-5xl sm:text-6xl font-bold tracking-tight mb-6">
                  Prove Your
                  <span className="text-transparent bg-clip-text bg-gradient-to-r from-brand-600 to-accent-500">
                    {' '}
                    Originality
                  </span>
                </h1>
                <p className="text-xl text-neutral-600 mb-8">
                  Cryptographic proof that your creative work is original. Protect against
                  plagiarism with blockchain-verified certificates.
                </p>
                <div className="flex flex-col sm:flex-row gap-4">
                  <Link href="/register">
                    <Button variant="primary" size="lg" className="w-full sm:w-auto">
                      Start Free Trial
                    </Button>
                  </Link>
                  <button className="btn btn-outline btn-lg w-full sm:w-auto">
                    Watch Demo
                  </button>
                </div>
              </div>
              <div className="hidden md:block">
                <div className="bg-gradient-to-br from-brand-100 to-accent-100 rounded-2xl p-8 aspect-square flex items-center justify-center">
                  <div className="text-center">
                    <Logo variant="default" size="lg" />
                  </div>
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* Features Section */}
        <section id="features" className="py-20 sm:py-32 bg-white">
          <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
            <div className="text-center mb-16">
              <h2 className="text-4xl sm:text-5xl font-bold mb-4">Powerful Features</h2>
              <p className="text-xl text-neutral-600 max-w-2xl mx-auto">
                Everything you need to protect and verify your creative work
              </p>
            </div>

            <div className="grid md:grid-cols-3 gap-8">
              {features.map((feature, index) => (
                <Card key={index} variant="hover">
                  <CardBody>
                    <div className="text-4xl mb-4">{feature.icon}</div>
                    <h3 className="text-lg font-semibold mb-2">{feature.title}</h3>
                    <p className="text-neutral-600">{feature.description}</p>
                  </CardBody>
                </Card>
              ))}
            </div>
          </div>
        </section>

        {/* How It Works */}
        <section id="how" className="py-20 sm:py-32 bg-neutral-50">
          <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
            <h2 className="text-4xl sm:text-5xl font-bold text-center mb-16">How It Works</h2>

            <div className="grid md:grid-cols-3 gap-8">
              {[
                {
                  step: '1',
                  title: 'Upload Content',
                  description: 'Upload your creative work to CreativeGuard in seconds.',
                },
                {
                  step: '2',
                  title: 'Generate Fingerprint',
                  description: 'Our algorithm creates a unique cryptographic fingerprint of your work.',
                },
                {
                  step: '3',
                  title: 'Get Certificate',
                  description: 'Receive a blockchain-verified certificate proving originality and date.',
                },
              ].map((item) => (
                <div key={item.step} className="relative">
                  <div className="absolute -top-12 left-0 w-12 h-12 bg-brand-600 text-white rounded-full flex items-center justify-center font-bold text-lg">
                    {item.step}
                  </div>
                  <Card className="pt-12">
                    <CardBody>
                      <h3 className="text-lg font-semibold mb-2">{item.title}</h3>
                      <p className="text-neutral-600">{item.description}</p>
                    </CardBody>
                  </Card>
                </div>
              ))}
            </div>
          </div>
        </section>

        {/* Pricing Section */}
        <section id="pricing" className="py-20 sm:py-32 bg-white">
          <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
            <div className="text-center mb-16">
              <h2 className="text-4xl sm:text-5xl font-bold mb-4">Simple Pricing</h2>
              <p className="text-xl text-neutral-600">
                Choose the perfect plan for your needs
              </p>
            </div>

            <div className="grid md:grid-cols-3 gap-8">
              {pricingPlans.map((plan) => (
                <Card
                  key={plan.name}
                  variant={plan.highlighted ? 'premium' : 'default'}
                  className={plan.highlighted ? 'md:scale-105 md:z-10' : ''}
                >
                  <CardBody>
                    <h3 className="text-2xl font-bold mb-2">{plan.name}</h3>
                    <p className="text-neutral-600 text-sm mb-6">{plan.description}</p>

                    <div className="mb-6">
                      <span className="text-4xl font-bold">{plan.price}</span>
                      <span className="text-neutral-600 ml-2">{plan.period}</span>
                    </div>

                    <Button
                      variant={plan.highlighted ? 'primary' : 'outline'}
                      className="w-full mb-8"
                    >
                      {plan.cta}
                    </Button>

                    <ul className="space-y-3">
                      {plan.features.map((feature) => (
                        <li key={feature} className="flex items-center gap-2">
                          <svg
                            className="w-5 h-5 text-green-500 flex-shrink-0"
                            fill="currentColor"
                            viewBox="0 0 20 20"
                          >
                            <path
                              fillRule="evenodd"
                              d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z"
                              clipRule="evenodd"
                            />
                          </svg>
                          <span className="text-sm text-neutral-600">{feature}</span>
                        </li>
                      ))}
                    </ul>
                  </CardBody>
                </Card>
              ))}
            </div>
          </div>
        </section>

        {/* CTA Section */}
        <section className="bg-gradient-to-r from-brand-600 to-accent-500 py-16 sm:py-24">
          <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 text-center">
            <h2 className="text-4xl sm:text-5xl font-bold text-white mb-6">
              Ready to Protect Your Work?
            </h2>
            <p className="text-xl text-brand-50 mb-8 max-w-2xl mx-auto">
              Join thousands of creators who trust CreativeGuard to protect their intellectual
              property.
            </p>
            <Link href="/register">
              <Button variant="primary" size="lg" className="bg-white text-brand-600 hover:bg-brand-50">
                Get Started Free
              </Button>
            </Link>
          </div>
        </section>
      </main>

      <Footer />
    </div>
  );
}
