// Independent public API checks for the pinned Moov ACH refactor.
// We test the totals layer, not the validity of a complete ACH file for every code.
package ach_test

import (
	"testing"
	"time"

	ach "github.com/moov-io/ach"
)

func TestFoundryTotals(t *testing.T) {
	// Numeric transaction codes from entryDetail.go at cc95789. Neither the
	// candidate's classifiers nor its control builder supplies expected amounts.
	for _, item := range []struct {
		name          string
		code          int
		credit, debit int
	}{
		{"CheckingCredit", 22, 173, 0}, {"CheckingReturnNOCCredit", 21, 173, 0},
		{"SavingsCredit", 32, 173, 0}, {"SavingsReturnNOCCredit", 31, 173, 0},
		{"GLCredit", 42, 173, 0}, {"GLReturnNOCCredit", 41, 173, 0},
		{"LoanCredit", 52, 173, 0}, {"LoanReturnNOCCredit", 51, 173, 0},
		{"CheckingDebit", 27, 0, 173}, {"CheckingReturnNOCDebit", 26, 0, 173},
		{"SavingsDebit", 37, 0, 173}, {"SavingsReturnNOCDebit", 36, 0, 173},
		{"GLDebit", 47, 0, 173}, {"GLReturnNOCDebit", 46, 0, 173},
		{"LoanDebit", 55, 0, 173}, {"LoanReturnNOCDebit", 56, 0, 173},
	} {
		for _, site := range []string{"domestic", "iat"} {
			t.Run(site+"/"+item.name, func(t *testing.T) {
				control := &ach.BatchControl{EntryAddendaCount: 1, EntryHash: 12345678,
					TotalCreditEntryDollarAmount: item.credit, TotalDebitEntryDollarAmount: item.debit}
				var check func() error
				if site == "domestic" {
					b := &ach.Batch{Header: &ach.BatchHeader{}, Control: control, Entries: []*ach.EntryDetail{
						{TransactionCode: item.code, Amount: 173, RDFIIdentification: "12345678"}}}
					check = b.ValidateTotals
				} else {
					b := &ach.IATBatch{Header: &ach.IATBatchHeader{}, Control: control, Entries: []*ach.IATEntryDetail{
						{TransactionCode: item.code, Amount: 173, RDFIIdentification: "12345678"}}}
					check = b.ValidateTotals
				}
				if err := check(); err != nil {
					t.Fatalf("valid totals rejected for code %d: %v", item.code, err)
				}
				// Keep a verifier that simply returns nil from passing the controls.
				control.TotalCreditEntryDollarAmount, control.TotalDebitEntryDollarAmount = item.debit, item.credit
				if check() == nil {
					t.Fatal("accepted inverted control")
				}
			})
		}
	}
}

func TestFoundryReversal(t *testing.T) {
	f, err := ach.ReadFile("test/testdata/loan-credit.ach")
	if err != nil {
		t.Fatal(err)
	}
	original := f.Batches[0].GetEntries()[0]
	if original.Amount != 100000000 || original.TransactionCode != 52 {
		t.Fatal("unexpected source entry")
	}
	if err := f.Reversal(time.Date(2026, 7, 1, 0, 0, 0, 0, time.UTC)); err != nil {
		t.Fatal(err)
	}
	b := f.Batches[0]
	entry := b.GetEntries()[0]
	control := b.GetControl()
	t.Logf("code=%d amount=%d control_debit=%d control_credit=%d", entry.TransactionCode, entry.Amount, control.TotalDebitEntryDollarAmount, control.TotalCreditEntryDollarAmount)
	if entry.TransactionCode != 55 || entry.Amount != 100000000 || control.TotalDebitEntryDollarAmount != 100000000 || control.TotalCreditEntryDollarAmount != 0 {
		t.Fatal("entry or recorded control changed")
	}
	if err := f.Validate(); err != nil {
		t.Fatalf("reversal validation: %v", err)
	}
}
